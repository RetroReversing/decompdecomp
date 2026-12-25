// The system IDO 4.1's translated programs run on: memory, start-up, and the IRIX 4 system calls they make
// (__init__.py says how the rest is made). A call that isn't here stops the program and says which.
#include "runtime.h"

#include <errno.h>
#include <fcntl.h>
#include <fenv.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/times.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

extern const struct Piece pieces[];
extern const struct Section sections[];
extern const uint32_t piece_count, entry_point, section_count, data_end;

#define STACK_TOP 0x7ffff000u
#define STACK_SIZE 0x04000000u
#define IRIX_NSIG 33

static uint8_t* memory;
static uint32_t heap_end;
static char tools[PATH_MAX]; // the folder this program is in, where the others are too

_Noreturn static void stop(const char* what, uint32_t value) {
    fflush(stdout);
    fprintf(stderr, "%s: %s 0x%x (translated IRIX program)\n", getprogname(), what, value);
    signal(SIGABRT, SIG_DFL);
    abort();
}
_Noreturn void lost(uint32_t pc) { stop("jumped to an address nothing was translated for:", pc); }
_Noreturn void unknown(uint32_t pc) { stop("instruction not translated at", pc); }
_Noreturn void broke(uint32_t code) { stop("break", code); }

Code piece_at(uint32_t pc) {
    uint32_t low = 0, high = piece_count;
    if (pc < pieces[0].address) lost(pc);
    while (high - low > 1) {
        const uint32_t middle = (low + high) / 2;
        if (pieces[middle].address <= pc) low = middle;
        else high = middle;
    }
    return pieces[low].code;
}

void call(struct Cpu* s, uint8_t* m, Code first, uint32_t target, uint32_t back) {
    const uint32_t sp = R(29);
    uint32_t at = first(s, m, target);
    while (at != back || R(29) != sp) at = piece_at(at)(s, m, at);
}

void set_fcsr(struct Cpu* s, uint32_t value) {
    static const int modes[] = { FE_TONEAREST, FE_TOWARDZERO, FE_UPWARD, FE_DOWNWARD };
    s->fcsr = value;
    fesetround(modes[value & 3]);
}

static void allow(uint32_t from, uint32_t to) {
    const uint32_t page = (uint32_t)getpagesize();
    from &= ~(page - 1);
    to = (to + page - 1) & ~(page - 1);
    if (mprotect(memory + from, to - from, PROT_READ | PROT_WRITE) != 0) stop("no memory at", from);
}

// SGI's programs name each other by their place on IRIX. Here they are all beside this one.
static const char* local(const char* path, char* buffer) {
    static const char* const places[] = { "/usr/lib/", "/usr/bin/", "/lib/", "/bin/" };
    for (size_t i = 0; i < sizeof(places) / sizeof(*places); i++) {
        const size_t size = strlen(places[i]);
        if (strncmp(path, places[i], size) == 0 && strchr(path + size, '/') == NULL) {
            snprintf(buffer, PATH_MAX, "%s/%s", tools, path + size);
            return buffer;
        }
    }
    return path;
}

static uint32_t irix_errno(int error) {
    if (error > 0 && error <= 34 && error != EDEADLK) return (uint32_t)error; // the same since the first Unix
    return error == EAGAIN ? 11 : error == ENAMETOOLONG ? 78 : error == ELOOP ? 90 : 22;
}

static void put_stat(uint32_t a, const struct stat* st) {
    uint8_t* m = memory;
    SW(a, (uint32_t)st->st_ino);
    SH(a + 4, st->st_dev);
    SH(a + 6, st->st_mode);
    SH(a + 8, st->st_nlink);
    SH(a + 10, st->st_uid);
    SH(a + 12, st->st_gid);
    SH(a + 14, st->st_rdev);
    SW(a + 16, (uint32_t)st->st_size);
    SW(a + 20, (uint32_t)st->st_atime);
    SW(a + 24, (uint32_t)st->st_mtime);
    SW(a + 28, (uint32_t)st->st_ctime);
}

static int open_flags(uint32_t flags) {
    return (int)(flags & 3) | (flags & 4 ? O_NONBLOCK : 0) | (flags & 8 ? O_APPEND : 0) | (flags & 0x100 ? O_CREAT : 0)
           | (flags & 0x200 ? O_TRUNC : 0) | (flags & 0x400 ? O_EXCL : 0) | (flags & 0x800 ? O_NOCTTY : 0);
}

static char** strings(uint32_t list) {
    const uint8_t* m = memory;
    size_t count = 0;
    while (LW(list + 4 * count)) count++;
    char** out = calloc(count + 1, sizeof(char*));
    for (size_t i = 0; i < count; i++) out[i] = (char*)memory + LW(list + 4 * i);
    return out;
}

static long run_program(const char* path, uint32_t argv, uint32_t envp) {
    char** args = strings(argv);
    char** env = strings(envp);
    execve(path, args, env);
    free(args);
    free(env);
    return -1;
}

// Which signal does what is only remembered; an ignored one is ignored. A caught one keeps this computer's own
// action (the compiler driver only uses them to delete its temporary files).
static uint32_t handlers[IRIX_NSIG];
static long set_signal(uint32_t number, uint32_t handler) {
    if (number == 0 || number >= IRIX_NSIG) {
        errno = EINVAL;
        return -1;
    }
    const uint32_t before = handlers[number];
    handlers[number] = handler;
    if (number <= 15 && number != SIGKILL) signal((int)number, handler == 1 ? SIG_IGN : SIG_DFL);
    return before;
}

void syscall_irix(struct Cpu* s, uint8_t* m) {
    const uint32_t a = R(4), b = R(5), c = R(6);
    char path[PATH_MAX];
    struct stat st;
    long result = 0;
    uint32_t second = R(3);
    errno = 0;
#define PATH(x) local((const char*)m + (x), path)
    switch (R(2)) {
        case 1001: _exit((int)a);
        case 1002:
            fflush(NULL);
            result = fork();
            second = result == 0; // the child is told by the second result
            break;
        case 1003: result = read((int)a, m + b, c); break;
        case 1004: result = write((int)a, m + b, c); break;
        case 1005: result = open(PATH(a), open_flags(b), c); break;
        case 1006: result = close((int)a); break;
        case 1007: {
            int status = 0;
            result = wait(&status);
            // IRIX's own words for it: how it ended, then its exit code or signal
            second = WIFEXITED(status) ? (uint32_t)WEXITSTATUS(status) << 8
                     : WIFSIGNALED(status) ? (uint32_t)WTERMSIG(status) | (WCOREDUMP(status) ? 0x80 : 0) : 0;
            break;
        }
        case 1008: result = open(PATH(a), O_WRONLY | O_CREAT | O_TRUNC, b); break;
        case 1010: result = unlink(PATH(a)); break;
        case 1013: result = time(NULL); break;
        case 1017: // brk
            if (a < data_end || a >= STACK_TOP - STACK_SIZE) {
                errno = ENOMEM;
                result = -1;
                break;
            }
            if (a > heap_end) {
                allow(heap_end, a);
                heap_end = a;
            }
            break;
        case 1018: // stat. "./" is only asked about by getcwd, for debug information: / is as good a folder as any,
                   // and finding the real one means reading every folder above it.
            result = stat(strcmp((const char*)m + a, "./") == 0 ? "/" : PATH(a), &st);
            if (result == 0) put_stat(b, &st);
            break;
        case 1019: result = lseek((int)a, (int32_t)b, (int)c); break;
        case 1020: result = getpid(); second = (uint32_t)getppid(); break;
        case 1028: result = fstat((int)a, &st); if (result == 0) put_stat(b, &st); break;
        case 1033: result = access(PATH(a), (int)b); break;
        case 1037: result = kill((int32_t)a, (int)b); break;
        case 1040: errno = EINVAL; result = -1; break; // syssgi: SGI's own hardware and file systems
        case 1041: result = dup((int)a); break;
        case 1043: { // times: in hundredths of a second
            struct tms t;
            const long hz = sysconf(_SC_CLK_TCK);
            const long now = (long)times(&t);
            SW(a, t.tms_utime * 100 / hz);
            SW(a + 4, t.tms_stime * 100 / hz);
            SW(a + 8, t.tms_cutime * 100 / hz);
            SW(a + 12, t.tms_cstime * 100 / hz);
            result = (now * 100 / hz) & 0x7fffffff;
            break;
        }
        case 1048: result = set_signal(a & 0xff, b); break;
        case 1054: errno = isatty((int)a) ? EINVAL : ENOTTY; result = -1; break; // ioctl: never a terminal's settings
        case 1059: result = run_program(PATH(a), b, c); break;
        case 1062: // fcntl
            if (b == 0) result = fcntl((int)a, F_DUPFD, (int)c);
            else if (b == 1) result = fcntl((int)a, F_GETFD);
            else if (b == 2) result = fcntl((int)a, F_SETFD, (int)c);
            else if (b == 3) {
                const int flags = fcntl((int)a, F_GETFL);
                result = flags < 0 ? -1 : (flags & 3) | (flags & O_NONBLOCK ? 4 : 0) | (flags & O_APPEND ? 8 : 0);
            } else stop("system call fcntl, command", b);
            break;
        case 1063: // ulimit: files of any size (in 512-byte blocks), and where brk ends
            if (a == 1 || a == 2) result = 0x3fffff;
            else if (a == 3) result = STACK_TOP - STACK_SIZE - 0x1000;
            else if (a == 4) result = 200; // open files
            else stop("system call ulimit, command", a);
            break;
        case 1108: snprintf((char*)m + a, b, "localhost"); break; // gethostname, for debug information
        default: stop("system call not translated:", R(2));
    }
    if (result == -1 && errno != 0) {
        R(2) = irix_errno(errno);
        R(7) = 1;
    } else {
        R(2) = (uint32_t)result;
        R(3) = second;
        R(7) = 0;
    }
}

static uint32_t push_string(uint32_t* at, const char* text) {
    const uint32_t size = (uint32_t)strlen(text) + 1;
    *at -= size;
    memcpy(memory + *at, text, size);
    return *at;
}

int main(int argc, char** argv, char** envp) {
    static struct Cpu cpu;
    char self[PATH_MAX];
    uint32_t size = sizeof(self);
    if (_NSGetExecutablePath(self, &size) != 0 || realpath(self, tools) == NULL) stop("cannot find itself", 0);
    *strrchr(tools, '/') = 0;

    // Only what the program has is readable, so that a stray pointer faults as it does on IRIX.
    memory = mmap(NULL, 1ull << 32, PROT_NONE, MAP_PRIVATE | MAP_ANON | MAP_NORESERVE, -1, 0);
    if (memory == MAP_FAILED) stop("no memory", 0);
    for (uint32_t i = 0; i < section_count; i++) {
        allow(sections[i].address, sections[i].address + sections[i].size);
        if (sections[i].image) memcpy(memory + sections[i].address, sections[i].image, sections[i].size);
    }
    // Address 0 reads as zeros: cpp prints to a null FILE for every file it starts on, which does nothing there.
    mprotect(memory, (size_t)getpagesize(), PROT_READ);
    heap_end = data_end;
    allow(STACK_TOP - STACK_SIZE, STACK_TOP);

    int envc = 0;
    while (envp[envc]) envc++;
    uint32_t at = STACK_TOP - 16;
    uint32_t* words = calloc((size_t)(argc + envc) + 3, 4);
    uint32_t count = 0;
    words[count++] = (uint32_t)argc;
    for (int i = 0; i < argc; i++) words[count++] = push_string(&at, argv[i]);
    count++;
    for (int i = 0; i < envc; i++) words[count++] = push_string(&at, envp[i]);
    count++;
    at = (at - count * 4) & ~15u;
    for (uint32_t i = 0; i < count; i++) store32(memory, at + 4 * i, words[i]);
    free(words);

    cpu.r[29] = at;
    uint32_t pc = entry_point;
    for (;;) pc = piece_at(pc)(&cpu, memory, pc);
}
