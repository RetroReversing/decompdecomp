//! A GBA game run without a window for a number of frames, from a script of button presses, writing memory, pictures, sound and one
//! function's calls to files (consoles/gba/matched/headless.py starts it and reads them).
//!
//! The hardware is gba-recomp's own (gba-core, MIT or Apache-2.0), the one Play uses. With --library the game runs with the
//! project's matched C, from the same library as Play; without, only the ROM's own instructions run, interpreted. Both go
//! through the same loop, which is gba-recomp's (`run_frame_native`), so two runs differ only by the C.

use gba_core::capi::{RcgBlock, RtApi, RT_API};
use gba_core::cpu::FLAG_I;
use gba_core::machine::IRQ_RETURN_ADDR;
use gba_core::{Bus, Machine, Mode};
use std::collections::HashMap;
use std::ffi::c_void;
use std::io::Write;

type Block = extern "C" fn(*const RtApi, *mut c_void) -> u32;
const ROM: u32 = 0x0800_0000;
/// Instructions one frame may take before the game counts as stuck (a frame is 280,896 cycles).
const STEPS: u64 = 5_000_000;

/// The library's functions: by address in the ROM, the rest in a map.
#[derive(Default)]
struct Blocks {
    rom: Vec<Option<Block>>,
    other: HashMap<u32, Block>,
}

impl Blocks {
    fn load(path: &str, rom: usize) -> Result<Blocks, String> {
        let mut out = Blocks { rom: vec![None; rom], other: HashMap::new() };
        // SAFETY: the library is the one matched/pipeline.py made, whose table has this layout.
        unsafe {
            let library = libloading::Library::new(path).map_err(|e| format!("{path}: {e}"))?;
            let count = **library.get::<*const u64>(b"rcg_block_count").map_err(|e| e.to_string())?;
            let first = *library.get::<*const RcgBlock>(b"rcg_blocks").map_err(|e| e.to_string())?;
            for b in std::slice::from_raw_parts(first, count as usize) {
                match b.key.checked_sub(ROM).map(|i| i as usize) {
                    Some(i) if i < out.rom.len() => out.rom[i] = Some(b.func),
                    _ => drop(out.other.insert(b.key, b.func)),
                }
            }
            std::mem::forget(library);
        }
        Ok(out)
    }

    fn get(&self, key: u32) -> Option<Block> {
        match key.checked_sub(ROM).map(|i| i as usize) {
            Some(i) if i < self.rom.len() => self.rom[i],
            _ if self.other.is_empty() => None,
            _ => self.other.get(&key).copied(),
        }
    }
}

/// One function's calls, a line of JSON each when it returns.
struct Recorder {
    key: u32,
    out: std::io::BufWriter<std::fs::File>,
    open: Vec<(u32, u32, String)>, // where it returns to, the stack pointer there, what is known already
    left: u64,
}

impl Recorder {
    fn see(&mut self, m: &mut Machine, key: u32) -> std::io::Result<()> {
        while let Some((back, sp, _)) = self.open.last() {
            if *back & !1 != key & !1 || *sp != m.cpu.regs[13] {
                break;
            }
            let (_, _, line) = self.open.pop().unwrap();
            let r = m.cpu.regs;
            writeln!(self.out, "{line},\"result\":[{},{}],\"end\":{}}}", r[0], r[1], m.bus.clock)?;
        }
        if key == self.key && self.left > 0 {
            self.left -= 1;
            let r = m.cpu.regs;
            let stack: Vec<String> = (0..8).map(|i| m.bus.read32(r[13].wrapping_add(4 * i)).to_string()).collect();
            let line = format!(
                "{{\"frame\":{},\"start\":{},\"args\":[{},{},{},{}],\"stack\":[{}],\"sp\":{}",
                m.bus.frames, m.bus.clock, r[0], r[1], r[2], r[3], stack.join(","), r[13]
            );
            self.open.push((r[14], r[13], line));
        }
        Ok(())
    }
}

fn frame(m: &mut Machine, blocks: &Blocks, recorder: &mut Option<Recorder>, stall: u64) -> Result<(), String> {
    let machine = m as *mut Machine as *mut c_void;
    m.bus.frame_ready = false;
    // idle cycles at the start of each frame: the same game, a little later (a check's measure of what depends on timing)
    m.bus.tick(stall);
    let mut steps = 0;
    while !m.bus.frame_ready {
        steps += 1;
        if steps > STEPS {
            return Err(format!("the game is stuck at {:08x}: frame {} never ended", m.cpu.regs[15], m.bus.frames));
        }
        if m.bus.halted
            || (m.cpu.regs[15] == IRQ_RETURN_ADDR && m.cpu.mode() == Mode::Irq)
            || (m.bus.irq_pending() && !m.cpu.flag(FLAG_I))
        {
            m.step();
            continue;
        }
        let key = m.cpu.regs[15] | m.cpu.thumb() as u32;
        if let Some(r) = recorder {
            r.see(m, key).map_err(|e| e.to_string())?;
        }
        match blocks.get(key) {
            Some(f) => drop(f(&RT_API, machine)),
            None => drop(m.step()),
        }
    }
    Ok(())
}

/// EWRAM, IWRAM, the I/O registers, palette, VRAM and OAM, in that order.
fn dump(m: &mut Machine) -> Vec<u8> {
    let mut io = m.bus.io.clone();
    io.resize(0x400, 0);
    // these the hardware model keeps elsewhere: DISPSTAT, VCOUNT, the timers, KEYINPUT, IE, IF, IME
    for at in [0x004, 0x006, 0x100, 0x104, 0x108, 0x10C, 0x130, 0x200, 0x202, 0x208] {
        let v = m.bus.read16(0x0400_0000 + at as u32);
        io[at..at + 2].copy_from_slice(&v.to_le_bytes());
    }
    [&m.bus.ewram[..], &m.bus.iwram, &io, &m.bus.palette, &m.bus.vram, &m.bus.oam].concat()
}

fn moments(value: &str) -> Result<(u64, String), String> {
    let (n, path) = value.split_once(':').ok_or("a file's moment is FRAME:FILE")?;
    Ok((n.parse().map_err(|e| format!("{n}: {e}"))?, path.to_string()))
}

fn run() -> Result<(), String> {
    let mut args = std::env::args().skip(1);
    let path = args.next().ok_or("usage: gba-headless ROM --frames N [--library FILE] [--input FRAME:KEYS,...] \
        [--dump FRAME:FILE] [--picture FRAME:FILE] [--audio FILE] [--save FILE] [--record ADDRESS:COUNT:FILE] \
        [--stall CYCLES]")?;
    let rom = std::fs::read(&path).map_err(|e| format!("{path}: {e}"))?;
    let size = rom.len();
    let (mut frames, mut input, mut dumps, mut pictures) = (0u64, Vec::new(), Vec::new(), Vec::new());
    let (mut audio, mut blocks, mut recorder, mut save) = (None, Blocks::default(), None, None);
    let mut stall = 0u64;
    while let Some(name) = args.next() {
        let value = args.next().ok_or(format!("{name} needs a value"))?;
        match name.as_str() {
            "--frames" => frames = value.parse().map_err(|e| format!("--frames: {e}"))?,
            "--library" => blocks = Blocks::load(&value, size)?,
            "--input" => {
                for point in value.split(',').filter(|p| !p.is_empty()) {
                    let (n, keys) = moments(point)?;
                    input.push((n, u16::from_str_radix(&keys, 16).map_err(|e| format!("--input: {e}"))?));
                }
            }
            "--stall" => stall = value.parse().map_err(|e| format!("--stall: {e}"))?,
            "--dump" => dumps.push(moments(&value)?),
            "--picture" => pictures.push(moments(&value)?),
            "--audio" => audio = Some(std::io::BufWriter::new(std::fs::File::create(&value).map_err(|e| format!("{value}: {e}"))?)),
            "--save" => save = Some(std::fs::read(&value).map_err(|e| format!("{value}: {e}"))?),
            "--record" => {
                let mut parts = value.splitn(3, ':');
                let (key, count) = (parts.next().unwrap_or(""), parts.next().unwrap_or(""));
                let file = parts.next().ok_or("--record is ADDRESS:COUNT:FILE")?;
                recorder = Some(Recorder {
                    key: u32::from_str_radix(key, 16).map_err(|e| format!("--record: {e}"))?,
                    out: std::io::BufWriter::new(std::fs::File::create(file).map_err(|e| format!("{file}: {e}"))?),
                    open: Vec::new(),
                    left: count.parse().map_err(|e| format!("--record: {e}"))?,
                });
            }
            other => return Err(format!("unknown option {other}")),
        }
    }
    let mut m = Box::new(Machine::new(rom));
    if let Some(data) = save {
        m.bus.load_save_data(&data);
    }
    for _ in 0..frames {
        let now = m.bus.frames;
        // the last press at or before this frame holds; the buttons read 0 when pressed
        m.bus.keys = 0x3FF & !input.iter().take_while(|(n, _)| *n <= now).last().map_or(0, |(_, keys)| *keys);
        frame(&mut m, &blocks, &mut recorder, stall)?;
        let now = m.bus.frames;
        for (_, file) in dumps.iter().filter(|(n, _)| *n == now) {
            std::fs::write(file, dump(&mut m)).map_err(|e| format!("{file}: {e}"))?;
        }
        for (_, file) in pictures.iter().filter(|(n, _)| *n == now) {
            let raw: Vec<u8> = m.bus.framebuffer.iter().flat_map(|p| p.to_le_bytes()).collect();
            std::fs::write(file, raw).map_err(|e| format!("{file}: {e}"))?;
        }
        let samples = std::mem::take(&mut m.bus.audio_buf);
        if let Some(out) = audio.as_mut() {
            let raw: Vec<u8> = samples.iter().flat_map(|s| s.to_le_bytes()).collect();
            out.write_all(&raw).map_err(|e| e.to_string())?;
        }
    }
    if let Some(out) = audio.as_mut() {
        out.flush().map_err(|e| e.to_string())?;
    }
    if let Some(r) = recorder.as_mut() {
        r.out.flush().map_err(|e| e.to_string())?;
    }
    println!("frames {} clock {} pc {:08x} swis {}", m.bus.frames, m.bus.clock, m.cpu.regs[15], m.bus.unhandled_swis);
    Ok(())
}

fn main() {
    if let Err(why) = run() {
        eprintln!("gba-headless: {why}");
        std::process::exit(1);
    }
}
