//! A GBA game run without a window for a number of frames, from a script of button presses, writing memory, pictures, sound and one
//! function's calls to files (consoles/gba/matched/headless.py starts it and reads them).
//!
//! The hardware is gba-recomp's own (gba-core, MIT or Apache-2.0), the one Play uses. With --library the game runs with the
//! project's matched C, from the same library as Play; without, only the ROM's own instructions run, interpreted. Both go
//! through the same loop, which is gba-recomp's (`run_frame_native`), so two runs differ only by the C.
//!
//! With --replay FILE it instead runs one function call from recorded states (the behaviour check, app/behaviour.py): each
//! line of FILE is a call's memory (the reference emulator's dump) and registers, run to the function's return and no further,
//! with no interrupts taken, writing what memory is left and saying what r0 and r1 hold.

use gba_core::capi::{RcgBlock, RtApi, RT_API};
use gba_core::cpu::{FLAG_I, FLAG_T};
use gba_core::machine::IRQ_RETURN_ADDR;
use gba_core::{Bus, Machine, Mode};
use std::collections::HashMap;
use std::ffi::c_void;
use std::io::Write;

type Block = extern "C" fn(*const RtApi, *mut c_void) -> u32;
const ROM: u32 = 0x0800_0000;
/// Instructions one frame may take before the game counts as stuck (a frame is 280,896 cycles).
const STEPS: u64 = 5_000_000;

/// Where a replayed call is told to return to: never code, and apart from the addresses runtime.c uses.
const BACK: u32 = 0x0F00_F000;
/// The game's time one replayed call may take (one second of it) before it counts as not returning.
const CALL_CYCLES: u64 = 60 * 280_896;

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

/// The instruction at `pc`, read without the bus (which would count the cycles): a halfword in Thumb state.
fn peek(m: &Machine, pc: u32, thumb: bool) -> u32 {
    let (area, at): (&[u8], usize) = match pc >> 24 {
        0x02 => (&m.bus.ewram, (pc & 0x3_FFFF) as usize),
        0x03 => (&m.bus.iwram, (pc & 0x7FFF) as usize),
        0x08..=0x0D => (&m.bus.rom, (pc & 0x01FF_FFFF) as usize),
        _ => return 0,
    };
    let size = if thumb { 2 } else { 4 };
    area.get(at..at + size).map_or(0, |b| b.iter().rev().fold(0, |v, x| v << 8 | u32::from(*x)))
}

/// Whether an instruction that moved the stack pointer down did it to make room for locals, writing none of it: `sub sp, #n`
/// and `add sp, rN` (Thumb), `sub` or `add` with sp as the result (ARM). A push writes what it takes, so it isn't one.
fn allocates(op: u32, thumb: bool) -> bool {
    if thumb {
        op & 0xFF80 == 0xB080 || op & 0xFF87 == 0x4485
    } else {
        matches!(op & 0x0DE0_F000, 0x0040_D000 | 0x0080_D000) && op & 0x0E00_0090 != 0x0000_0090
    }
}

/// One instruction; with `fill`, the locals it makes room for are filled with that byte. Their contents are whatever an
/// earlier call left, which no program may depend on: a run that changes with the byte is one that did (--fill).
fn instruction(m: &mut Machine, fill: Option<u8>) {
    let Some(byte) = fill else {
        m.step();
        return;
    };
    let (pc, sp, thumb, mode) = (m.cpu.regs[15], m.cpu.regs[13], m.cpu.thumb(), m.cpu.mode());
    m.step();
    let now = m.cpu.regs[13];
    if now >= sp || sp - now > 0x8000 || m.cpu.mode() != mode || !allocates(peek(m, pc, thumb), thumb) {
        return;
    }
    let (area, mask) = match sp >> 24 {
        0x02 => (&mut m.bus.ewram, 0x3_FFFF),
        0x03 => (&mut m.bus.iwram, 0x7FFF),
        _ => return,
    };
    let (from, to) = ((now & mask) as usize, ((now & mask) + (sp - now)) as usize);
    if let Some(locals) = area.get_mut(from..to) {
        locals.fill(byte);
    }
}

fn frame(m: &mut Machine, blocks: &Blocks, recorder: &mut Option<Recorder>, stall: u64, fill: Option<u8>) -> Result<(), String> {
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
            None => instruction(m, fill),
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

/// EWRAM, IWRAM, the I/O registers, palette, VRAM and OAM, as `dump` writes them (the reference emulator's format).
fn load_memory(m: &mut Machine, image: &[u8]) -> Result<(), String> {
    if image.len() < 0x40000 + 0x8000 + 0x400 + 0x400 + 0x18000 + 0x400 {
        return Err("a recorded call's memory is cut short".into());
    }
    let mut at = 0;
    let mut take = |size: usize| {
        at += size;
        &image[at - size..at]
    };
    m.bus.ewram.copy_from_slice(take(0x40000));
    m.bus.iwram.copy_from_slice(take(0x8000));
    let io = take(0x400).to_vec();
    m.bus.palette.copy_from_slice(take(0x400));
    m.bus.vram.copy_from_slice(take(0x18000));
    m.bus.oam.copy_from_slice(take(0x400));
    let half = |a: usize| u16::from_le_bytes([io[a], io[a + 1]]);
    m.bus.io[..0x400].copy_from_slice(&io);
    m.bus.reg_ie = half(0x200);
    m.bus.ime = half(0x208) & 1 != 0;
    m.bus.keys = half(0x130);
    // the timers, so a count read or waited for goes on as it did
    for timer in 0..4u32 {
        let at = 0x100 + 4 * timer;
        m.bus.write16(0x0400_0000 + at, half(at as usize));
        m.bus.write16(0x0400_0002 + at, half(at as usize + 2));
    }
    Ok(())
}

/// One recorded call, to its return: ("ok" or why it didn't return, the lowest stack pointer seen in the ROM's code).
fn replay(m: &mut Machine, blocks: &Blocks, sp: u32) -> (&'static str, u32) {
    let machine = m as *mut Machine as *mut c_void;
    let (start, mut steps, mut low) = (m.bus.clock, 0u64, sp);
    loop {
        let pc = m.cpu.regs[15];
        if pc == BACK {
            return (if m.cpu.regs[13] == sp { "ok" } else { "stack" }, low);
        }
        steps += 1;
        if m.bus.halted || m.bus.intr_wait_armed {
            return ("waits", low);
        }
        if steps > STEPS || m.bus.clock - start > CALL_CYCLES {
            return ("stuck", low);
        }
        m.bus.frame_ready = false; // (or the C would leave for the machine at every block once a frame has passed)
        match blocks.get(pc | m.cpu.thumb() as u32) {
            Some(f) => drop(f(&RT_API, machine)),
            None => drop(m.step()),
        }
        let now = m.cpu.regs[13];
        if now < low && now >> 24 == sp >> 24 {
            low = now;
        }
    }
}

/// The calls of --replay's file: "pc r0 ... r14 cpsr phase memory result", hex but the files. Each in a machine of its own,
/// `phase` cycles into the frame, so that what depends on when a call runs shows as its results differing.
fn replays(rom: &[u8], file: &str, blocks: &Blocks) -> Result<(), String> {
    let list = std::fs::read_to_string(file).map_err(|e| format!("{file}: {e}"))?;
    for (n, line) in list.lines().enumerate() {
        let parts: Vec<&str> = line.split('\t').collect();
        if parts.len() != 20 {
            return Err(format!("{file}: line {} is not a call", n + 1));
        }
        let number = |s: &str| u32::from_str_radix(s, 16).map_err(|e| format!("{file}: {e}"));
        let mut words = [0u32; 18];
        for (word, text) in words.iter_mut().zip(&parts) {
            *word = number(text)?;
        }
        let (memory, result) = (parts[18], parts[19]);
        let mut m = Box::new(Machine::new(rom.to_vec()));
        m.bus.tick(words[17] as u64);
        load_memory(&mut m, &std::fs::read(memory).map_err(|e| format!("{memory}: {e}"))?)?;
        let cpsr = words[16];
        m.cpu.set_cpsr(cpsr | FLAG_I);
        m.cpu.regs[..15].copy_from_slice(&words[1..16]);
        m.cpu.regs[14] = BACK | u32::from(cpsr & FLAG_T != 0);
        m.cpu.regs[15] = words[0];
        let sp = m.cpu.regs[13];
        let (status, low) = replay(&mut m, blocks, sp);
        let mut left = dump(&mut m);
        if let Some(saved) = m.bus.save_data() {
            left.extend_from_slice(saved);
        }
        std::fs::write(result, left).map_err(|e| format!("{result}: {e}"))?;
        let r = m.cpu.regs;
        println!("call {n} {status} {:08x} {:08x} {low:08x}", r[0], r[1]);
        std::io::stdout().flush().map_err(|e| e.to_string())?;
    }
    Ok(())
}

fn moments(value: &str) -> Result<(u64, String), String> {
    let (n, path) = value.split_once(':').ok_or("a file's moment is FRAME:FILE")?;
    Ok((n.parse().map_err(|e| format!("{n}: {e}"))?, path.to_string()))
}

fn run() -> Result<(), String> {
    let mut args = std::env::args().skip(1);
    let path = args.next().ok_or("usage: gba-headless ROM --frames N [--library FILE] [--input FRAME:KEYS,...] \
        [--dump FRAME:FILE] [--picture FRAME:FILE] [--audio FILE] [--save FILE] [--record ADDRESS:COUNT:FILE] \
        [--stall CYCLES] [--fill BYTE]")?;
    let rom = std::fs::read(&path).map_err(|e| format!("{path}: {e}"))?;
    let size = rom.len();
    let (mut frames, mut input, mut dumps, mut pictures) = (0u64, Vec::new(), Vec::new(), Vec::new());
    let (mut audio, mut blocks, mut recorder, mut save) = (None, Blocks::default(), None, None);
    let (mut stall, mut fill) = (0u64, None);
    let mut calls = None;
    while let Some(name) = args.next() {
        let value = args.next().ok_or(format!("{name} needs a value"))?;
        match name.as_str() {
            "--frames" => frames = value.parse().map_err(|e| format!("--frames: {e}"))?,
            "--replay" => calls = Some(value),
            "--library" => blocks = Blocks::load(&value, size)?,
            "--input" => {
                for point in value.split(',').filter(|p| !p.is_empty()) {
                    let (n, keys) = moments(point)?;
                    input.push((n, u16::from_str_radix(&keys, 16).map_err(|e| format!("--input: {e}"))?));
                }
            }
            "--stall" => stall = value.parse().map_err(|e| format!("--stall: {e}"))?,
            "--fill" => fill = Some(u8::from_str_radix(&value, 16).map_err(|e| format!("--fill: {e}"))?),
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
    if let Some(file) = calls {
        return replays(&rom, &file, &blocks);
    }
    let mut m = Box::new(Machine::new(rom));
    if let Some(data) = save {
        m.bus.load_save_data(&data);
    }
    for _ in 0..frames {
        let now = m.bus.frames;
        // the last press at or before this frame holds; the buttons read 0 when pressed
        m.bus.keys = 0x3FF & !input.iter().take_while(|(n, _)| *n <= now).last().map_or(0, |(_, keys)| *keys);
        frame(&mut m, &blocks, &mut recorder, stall, fill)?;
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
