/* Runs a translated compiler: loads the original program's data, and does what it asks of Windows.
 *     cc1thm-native cc1thm.exe [the compiler's arguments]
 * Exits with 97 for anything it can't do; the caller then runs the original. */
#include "runtime.h"
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/time.h>
#include <unistd.h>

#define TRAP_STATUS 97
#define IMPORTS 0xf0000000u
#define HEAP 0x10000000u
#define HEAP_END 0x70000000u
#define PAGES 0x80000000u /* VirtualAlloc's */
#define PAGES_END 0xe0000000u
#define STACK_TOP 0x7ff00000u

struct cpu cpu;
static u16 *slots; /* a function's number + 1, by its address / 16; the few that aren't aligned are searched */
static u32 command_line, environment;
static char **program_argv;

_Noreturn void trap(u32 address) {
    if (getenv("PRODG_NATIVE_DEBUG")) fprintf(stderr, "native compiler: can't go on at %#x\n", address);
    _exit(TRAP_STATUS);
}
static void crashed(int sig) { (void)sig; _exit(TRAP_STATUS); }

void indirect(u32 address) {
    if (address >= IMPORTS && address - IMPORTS < import_count) { imports[address - IMPORTS].run(); return; }
    u32 at = address - sections[0].va;
    if (at < sections[0].vsize) {
        u32 n = slots[at >> 4];
        if (n && functions[n - 1].address == address) { functions[n - 1].run(); return; }
        for (u32 lo = 0, hi = function_count; lo < hi;) {
            u32 mid = (lo + hi) / 2;
            if (functions[mid].address == address) { functions[mid].run(); return; }
            if (functions[mid].address < address) lo = mid + 1; else hi = mid;
        }
    }
    trap(address);
}

s64 to_int(double v, int bits) {
    static double (*const round_as[4])(double) = {nearbyint, floor, ceil, trunc};
    v = round_as[(cpu.cw >> 10) & 3](v);
    double limit = ldexp(1, bits - 1);
    return v >= -limit && v < limit ? (s64)v : (s64)(~0ull << (bits - 1));
}

/* ---- memory ---- */
static u32 heap_next = HEAP, pages_next = PAGES, free_lists[32];
static u32 heap_new(u32 size) { /* powers of two; the size asked for is kept before the block */
    int c = 4;
    while ((1ull << c) < (u64)size + 16) c++;
    u32 p = free_lists[c];
    if (p) free_lists[c] = M32(p + 16);
    else {
        if ((u64)heap_next + (1ull << c) > HEAP_END) return 0;
        p = heap_next; heap_next += 1u << c;
    }
    M32(p) = size; M32(p + 4) = c;
    return p + 16;
}
static void heap_free(u32 p) { if (p) { u32 c = M32(p - 12); M32(p) = free_lists[c]; free_lists[c] = p - 16; } }

/* ---- KERNEL32, each with its arguments on the program's stack, which it removes ---- */
#define ARG(i) M32(cpu.esp + 4 + 4 * (i))
#define API(name, n) static u32 do_##name(void); void api_##name(void) { u32 r = do_##name(); \
    cpu.eax = r; cpu.esp += 4 + 4 * (n); } static u32 do_##name(void)
#define TEXT(a) ((char *)&M8(a))
static u32 last_error;
static u32 failed(void) { last_error = errno == ENOENT ? 2 : errno == EACCES ? 5 : errno == EEXIST ? 80 : 1; return 0; }

API(RtlUnwind, 4) { trap(0xf001); }
API(UnhandledExceptionFilter, 1) { trap(0xf002); }
API(ExitProcess, 1) { exit(ARG(0)); }
API(TerminateProcess, 2) { _exit(ARG(1)); }
API(GetCurrentProcess, 0) { return 0xffffffff; }
API(GetCurrentProcessId, 0) { return getpid(); }
API(HeapCreate, 3) { return 0x1000; }
API(HeapDestroy, 1) { return 1; }
API(HeapAlloc, 3) {
    u32 p = heap_new(ARG(2));
    if (p && ARG(1) & 8) memset(&M8(p), 0, ARG(2));
    return p;
}
API(HeapFree, 3) { heap_free(ARG(2)); return 1; }
API(HeapReAlloc, 4) {
    u32 old = ARG(2), size = ARG(3), was = M32(old - 16);
    if (size + 16ull <= 1ull << M32(old - 12)) { M32(old - 16) = size; return old; }
    if (ARG(1) & 0x10) return 0; /* in place only */
    u32 p = heap_new(size);
    if (!p) return 0;
    memcpy(&M8(p), &M8(old), was);
    if (ARG(1) & 8) memset(&M8(p + was), 0, size - was);
    heap_free(old);
    return p;
}
API(HeapSize, 3) { return M32(ARG(2) - 16); }
API(VirtualAlloc, 4) {
    if (ARG(0)) return ARG(0); /* commits what it reserved: all of it is there already */
    u32 size = (ARG(1) + 0xffffu) & ~0xffffu, p = pages_next;
    if ((u64)p + size > PAGES_END) return 0;
    pages_next += size;
    return p;
}
API(VirtualFree, 3) {
    /* pages committed again read as zeros */
    if (ARG(2) & 0x4000) memset(&M8(ARG(0)), 0, ARG(1));
    return 1;
}
API(IsBadReadPtr, 2) { return ARG(0) < 0x1000; }
API(IsBadWritePtr, 2) { return ARG(0) < 0x1000; }
API(IsBadCodePtr, 1) { return ARG(0) < 0x1000; }
API(GetLastError, 0) { return last_error; }
API(SetLastError, 1) { last_error = ARG(0); return 0; }
API(SetConsoleCtrlHandler, 2) { return 1; }
API(GetCommandLineA, 0) { return command_line; }
API(GetVersion, 0) { return 0x0a280105; }
API(SetHandleCount, 1) { return ARG(0); }
API(SetUnhandledExceptionFilter, 1) { return 0; }
API(GetStartupInfoA, 1) { memset(&M8(ARG(0)), 0, 68); M32(ARG(0)) = 68; return 0; }
API(GetProcAddress, 2) { return 0; }
API(LoadLibraryA, 1) { return 0; }
API(GetModuleHandleA, 1) { return ARG(0) ? 0 : 0x400000; }
API(GetModuleFileNameA, 3) { snprintf(TEXT(ARG(1)), ARG(2), "%s", program_argv[1]); return strlen(TEXT(ARG(1))); }
API(GetEnvironmentStrings, 0) { return environment; }
API(GetEnvironmentStringsW, 0) { return 0; }
API(FreeEnvironmentStringsA, 1) { return 1; }
API(FreeEnvironmentStringsW, 1) { return 1; }
static u32 filetime(u32 to) {
    struct timeval now;
    gettimeofday(&now, 0);
    M64(to) = (now.tv_sec + 11644473600ull) * 10000000ull + now.tv_usec * 10ull;
    return 0;
}
API(GetSystemTimeAsFileTime, 1) { return filetime(ARG(0)); }
API(GetACP, 0) { return 1252; }
API(GetOEMCP, 0) { return 437; }
API(GetCPInfo, 2) { memset(&M8(ARG(1)), 0, 20); M32(ARG(1)) = 1; M8(ARG(1) + 4) = '?'; return 1; }

/* Characters: Latin-1, enough for the C locale the compilers stay in. */
static u32 length8(u32 s, u32 n) { return n == ~0u ? (u32)strlen(TEXT(s)) + 1 : n; }
static u32 length16(u32 s, u32 n) { if (n == ~0u) for (n = 0; M16(s + 2 * n++);) {} return n; }
API(MultiByteToWideChar, 6) {
    u32 n = length8(ARG(2), ARG(3));
    if (!ARG(5)) return n;
    if (n > ARG(5)) { last_error = 122; return 0; }
    for (u32 i = 0; i < n; i++) M16(ARG(4) + 2 * i) = M8(ARG(2) + i);
    return n;
}
API(WideCharToMultiByte, 8) {
    u32 n = length16(ARG(2), ARG(3));
    if (!ARG(5)) return n;
    if (n > ARG(5)) { last_error = 122; return 0; }
    for (u32 i = 0; i < n; i++) { u32 c = M16(ARG(2) + 2 * i); M8(ARG(4) + i) = c < 256 ? c : '?'; }
    return n;
}
static u32 kind(u32 c) {
    u32 k = 0;
    if ((c >= 'A' && c <= 'Z') || (c >= 0xc0 && c <= 0xde && c != 0xd7)) k |= 0x101;
    if ((c >= 'a' && c <= 'z') || (c >= 0xdf && c <= 0xff && c != 0xf7)) k |= 0x102;
    if (c >= '0' && c <= '9') k |= 0x84;
    if ((c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F')) k |= 0x80;
    if (c == ' ' || (c >= 9 && c <= 13) || c == 0xa0) k |= 8;
    if (c == ' ' || c == 9 || c == 0xa0) k |= 0x40;
    if (c < 32 || (c >= 0x7f && c < 0xa0)) k |= 0x20;
    if (!k && c < 256) k |= 0x10;
    return k;
}
API(GetStringTypeA, 5) {
    u32 n = length8(ARG(2), ARG(3));
    for (u32 i = 0; i < n; i++) M16(ARG(4) + 2 * i) = kind(M8(ARG(2) + i));
    return 1;
}
API(GetStringTypeW, 4) {
    u32 n = length16(ARG(1), ARG(2));
    for (u32 i = 0; i < n; i++) M16(ARG(3) + 2 * i) = kind(M16(ARG(1) + 2 * i));
    return 1;
}
static u32 mapped(u32 c, u32 how) {
    if (how & 0x100 && kind(c) & 1) return c + 32;
    if (how & 0x200 && kind(c) & 2 && c != 0xdf && c != 0xff) return c - 32;
    return c;
}
API(LCMapStringA, 6) {
    u32 n = length8(ARG(2), ARG(3));
    if (!ARG(5)) return n;
    if (n > ARG(5)) { last_error = 122; return 0; }
    for (u32 i = 0; i < n; i++) M8(ARG(4) + i) = mapped(M8(ARG(2) + i), ARG(1));
    return n;
}
API(LCMapStringW, 6) {
    u32 n = length16(ARG(2), ARG(3));
    if (!ARG(5)) return n;
    if (n > ARG(5)) { last_error = 122; return 0; }
    for (u32 i = 0; i < n; i++) M16(ARG(4) + 2 * i) = mapped(M16(ARG(2) + 2 * i), ARG(1));
    return n;
}

/* getenv's comparison: 1 less, 2 equal, 3 greater. The C runtime tries W first and uses A when it fails. */
API(CompareStringA, 6) {
    u32 n = length8(ARG(2), ARG(3)), m = length8(ARG(4), ARG(5));
    for (u32 i = 0; i < n && i < m; i++) {
        u32 a = M8(ARG(2) + i), b = M8(ARG(4) + i);
        if (ARG(1) & 1) { a = mapped(a, 0x100); b = mapped(b, 0x100); }
        if (a != b) return a < b ? 1 : 3;
        if (!a) break;
    }
    return n < m ? 1 : n == m ? 2 : 3;
}
API(CompareStringW, 6) { return 0; }
API(SetEnvironmentVariableA, 2) { return 1; }

/* Files: a handle is the descriptor + 0x100. */
static int fd_of(u32 handle) { return (int)handle - 0x100; }
static const char *host_path(u32 name, char *out) {
    char *o = out;
    for (const char *s = TEXT(name); *s && o < out + 4095; s++) *o++ = *s == '\\' ? '/' : *s;
    *o = 0;
    return (out[0] == 'Z' || out[0] == 'z') && out[1] == ':' ? out + 2 : out;
}
API(GetStdHandle, 1) { u32 n = -10 - (s32)ARG(0); return n < 3 ? 0x100 + n : ~0u; }
API(SetStdHandle, 2) { return 1; }
API(GetFileType, 1) {
    int fd = fd_of(ARG(0));
    off_t at = lseek(fd, 0, SEEK_CUR);
    return at >= 0 && !isatty(fd) ? 1 : isatty(fd) ? 2 : 3;
}
API(CreateFileA, 7) {
    static const int how[] = {0, O_CREAT | O_EXCL, O_CREAT | O_TRUNC, 0, O_CREAT, O_TRUNC};
    char path[4096];
    u32 access = ARG(1), mode = ARG(4);
    if (mode > 5) trap(0xf003);
    int fd = open(host_path(ARG(0), path), (access >> 30 == 3 ? O_RDWR : access & 0x40000000 ? O_WRONLY : O_RDONLY) | how[mode], 0666);
    if (fd < 0) { failed(); return ~0u; }
    last_error = 0;
    return 0x100 + fd;
}
API(CloseHandle, 1) { return close(fd_of(ARG(0))) == 0; }
API(ReadFile, 5) {
    ssize_t n = read(fd_of(ARG(0)), &M8(ARG(1)), ARG(2));
    if (ARG(3)) M32(ARG(3)) = n < 0 ? 0 : n;
    return n < 0 ? failed() : 1;
}
API(WriteFile, 5) {
    u32 done = 0;
    while (done < ARG(2)) {
        ssize_t n = write(fd_of(ARG(0)), &M8(ARG(1) + done), ARG(2) - done);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) { if (ARG(3)) M32(ARG(3)) = done; return failed(); }
        done += n;
    }
    if (ARG(3)) M32(ARG(3)) = done;
    return 1;
}
API(FlushFileBuffers, 1) { return 1; }
API(SetFilePointer, 4) {
    off_t to = (s32)ARG(1);
    if (ARG(2)) to = (off_t)((u64)M32(ARG(2)) << 32 | ARG(1));
    to = lseek(fd_of(ARG(0)), to, ARG(3) == 0 ? SEEK_SET : ARG(3) == 1 ? SEEK_CUR : SEEK_END);
    if (to < 0) { failed(); return ~0u; }
    if (ARG(2)) M32(ARG(2)) = (u64)to >> 32;
    last_error = 0;
    return to;
}
API(SetEndOfFile, 1) { int fd = fd_of(ARG(0)); return ftruncate(fd, lseek(fd, 0, SEEK_CUR)) == 0; }
API(DeleteFileA, 1) { char path[4096]; return unlink(host_path(ARG(0), path)) == 0 ? 1 : failed(); }
API(GetCurrentDirectoryA, 2) {
    char path[4096] = "Z:";
    if (!getcwd(path + 2, 4000)) return failed();
    u32 n = strlen(path);
    if (n >= ARG(0)) return n + 1;
    for (char *s = path; *s; s++) if (*s == '/') *s = '\\';
    memcpy(TEXT(ARG(1)), path, n + 1);
    return n;
}
API(GetFullPathNameA, 4) { trap(0xf004); }
API(GetDriveTypeA, 1) { return 3; }

/* ---- start ---- */
static u32 text_next = 0x100000;
static u32 put_text(const char *s, u32 n) { u32 p = text_next; memcpy(&M8(p), s, n); text_next += n; return p; }

static void quote(const char *s) { /* so that the C runtime splits the line into the same arguments again */
    int plain = *s != 0;
    for (const char *t = s; *t; t++) if (*t == ' ' || *t == '\t' || *t == '"') plain = 0;
    if (plain) { put_text(s, strlen(s)); return; }
    put_text("\"", 1);
    for (;; s++) {
        u32 n = 0;
        while (*s == '\\') { n++; s++; }
        for (u32 i = 0; i < (*s && *s != '"' ? n : 2 * n); i++) put_text("\\", 1);
        if (!*s) break;
        if (*s == '"') put_text("\\", 1);
        put_text(s, 1);
    }
    put_text("\"", 1);
}

static void *run(void *unused) {
    (void)unused;
    indirect(entry_point);
    exit(cpu.eax);
}

extern char **environ;
int main(int argc, char **argv) {
    program_argv = argv;
    if (argc < 2) { fprintf(stderr, "usage: %s ORIGINAL.exe [arguments]\n", argv[0]); return TRAP_STATUS; }
    /* the first 64 KB stay unmapped, as on Windows: using a null pointer ends the program */
    if (mmap((void *)(MEMORY + 0x10000), 0xffff0000ull, PROT_READ | PROT_WRITE,
             MAP_PRIVATE | MAP_ANON | MAP_FIXED | MAP_NORESERVE, -1, 0) == MAP_FAILED) { perror("mmap"); return TRAP_STATUS; }
    FILE *f = fopen(argv[1], "rb");
    a32 *program = malloc(program_size);
    if (!f || !program || fread(program, 1, program_size, f) != program_size || fgetc(f) != EOF) {
        fprintf(stderr, "%s isn't the program this was made from\n", argv[1]);
        return TRAP_STATUS;
    }
    fclose(f);
    u64 digest = 0xcbf29ce484222325ull;
    for (u32 i = 0; i < program_size / 4; i++) digest = (digest ^ program[i]) * 0x100000001b3ull;
    if (digest != program_digest) { fprintf(stderr, "%s isn't the program this was made from\n", argv[1]); return TRAP_STATUS; }
    for (u32 i = 0; i < section_count; i++) memcpy(&M8(sections[i].va), (u8 *)program + sections[i].offset, sections[i].size);
    free(program);
    for (u32 i = 0; i < import_count; i++) M32(imports[i].slot) = IMPORTS + i;
    slots = calloc((sections[0].vsize >> 4) + 1, sizeof *slots);
    for (u32 i = 0; i < function_count; i++)
        if (functions[i].address % 16 == 0) slots[(functions[i].address - sections[0].va) >> 4] = i + 1;
    environment = text_next;
    for (char **e = environ; *e; e++) if (text_next < 0x180000 && strlen(*e) < 0x8000) put_text(*e, strlen(*e) + 1);
    put_text("\0", 2);
    command_line = text_next;
    for (int i = 1; i < argc; i++) {
        if (text_next + 2 * strlen(argv[i]) > 0x3f0000) return TRAP_STATUS;
        if (i > 1) put_text(" ", 1);
        quote(argv[i]);
    }
    put_text("", 1);
    signal(SIGSEGV, crashed); signal(SIGBUS, crashed); signal(SIGILL, crashed); signal(SIGTRAP, crashed);
    M32(TIB) = 0xffffffff;
    cpu.cw = 0x27f;
    cpu.esp = STACK_TOP - 0x100;
    M32(cpu.esp) = 0;
    pthread_attr_t big;
    pthread_t thread;
    pthread_attr_init(&big);
    pthread_attr_setstacksize(&big, 1ull << 30); /* the compilers recurse deeply on big expressions */
    if (pthread_create(&thread, &big, run, 0)) { perror("thread"); return TRAP_STATUS; }
    pthread_join(thread, 0);
    return TRAP_STATUS;
}
