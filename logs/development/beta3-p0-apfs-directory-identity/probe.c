#define _DARWIN_C_SOURCE 1
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

static ino_t inode_at(int parent, const char *name) {
    struct stat current;
    if (fstatat(parent, name, &current, AT_SYMLINK_NOFOLLOW) == 0) {
        return current.st_ino;
    }
    assert(errno == ENOENT);
    return 0;
}

// The second actor cannot move the source before the first actor verifies it.
// The first actor cannot invoke its syscall before it receives the replacement inode.
static ino_t replace_after_review(int parent, const char *source) {
    int ready[2], installed[2];
    assert(pipe(ready) == 0 && pipe(installed) == 0);
    pid_t actor = fork();
    assert(actor >= 0);
    if (actor == 0) {
        close(ready[1]);
        close(installed[0]);
        char permission;
        assert(read(ready[0], &permission, 1) == 1);
        assert(renameat(parent, source, parent, "moved-aside") == 0);
        assert(mkdirat(parent, source, 0700) == 0);
        ino_t replacement = inode_at(parent, source);
        assert(write(installed[1], &replacement, sizeof(replacement)) == sizeof(replacement));
        _exit(0);
    }
    close(ready[0]);
    close(installed[1]);
    assert(write(ready[1], "v", 1) == 1);
    close(ready[1]);
    ino_t inode;
    assert(read(installed[0], &inode, sizeof(inode)) == sizeof(inode));
    close(installed[0]);
    int status;
    assert(waitpid(actor, &status, 0) == actor && WIFEXITED(status) && WEXITSTATUS(status) == 0);
    return inode;
}

static void show(const char *scenario, int rc, int error, ino_t expected,
                 ino_t replacement, ino_t active, ino_t aside, ino_t parked) {
    printf("%s rc=%d errno=%d expected=%llu replacement=%llu active=%llu aside=%llu parked=%llu\n",
           scenario, rc, error, (unsigned long long)expected, (unsigned long long)replacement,
           (unsigned long long)active, (unsigned long long)aside, (unsigned long long)parked);
}

static void scenario(int root, const char *name, const char *source) {
    assert(mkdirat(root, name, 0700) == 0);
    int parent = openat(root, name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW);
    assert(parent >= 0 && mkdirat(parent, source, 0700) == 0);
    int opened = openat(parent, source, O_RDONLY | O_DIRECTORY | O_NOFOLLOW);
    struct stat expected;
    assert(opened >= 0 && fstat(opened, &expected) == 0 && inode_at(parent, source) == expected.st_ino);
    int fd, rc, error;
    ino_t parked = 0;
    unsigned rename_flags = RENAME_NOFOLLOW_ANY | RENAME_RESOLVE_BENEATH;
    const int remove_flags = AT_REMOVEDIR | AT_SYMLINK_NOFOLLOW_ANY | AT_RESOLVE_BENEATH | AT_NODELETEBUSY;
    if (!strcmp(name, "destination-collision") || !strcmp(name, "replacement-swap")) {
        assert(mkdirat(parent, "journal-slot", 0700) == 0);
        parked = inode_at(parent, "journal-slot");
    }
    ino_t replaced = replace_after_review(parent, source);
    assert(replaced != expected.st_ino);
    assert(fstat(opened, &expected) == 0 && inode_at(parent, "moved-aside") == expected.st_ino);
    if (!strcmp(name, "replacement-name-delete")) {
        errno = 0;
        rc = unlinkat(parent, source, remove_flags);
        error = errno;
        assert(rc == 0 && inode_at(parent, source) == 0 && inode_at(parent, "moved-aside") == expected.st_ino);
    } else if (!strcmp(name, "open-descriptor-empty-remove")) {
        errno = 0;
        rc = unlinkat(opened, "", AT_REMOVEDIR | AT_FDONLY);
        error = errno;
        assert(rc == -1 && error == EINVAL && inode_at(parent, source) == replaced);
        errno = 0;
        fd = unlinkat(opened, "", AT_REMOVEDIR);
        assert(fd == -1 && errno == ENOENT);
    } else if (!strcmp(name, "moved-object-id-delete")) {
        char object_path[128];
        snprintf(object_path, sizeof(object_path), "/.vol/%u/%llu", (unsigned)expected.st_dev,
                 (unsigned long long)expected.st_ino);
        struct stat object;
        assert(stat(object_path, &object) == 0 && object.st_dev == expected.st_dev && object.st_ino == expected.st_ino);
        errno = 0;
        rc = rmdir(object_path);
        error = errno;
        assert(rc == 0 && inode_at(parent, "moved-aside") == 0 && inode_at(parent, source) == replaced);
    } else if (!strcmp(name, "exclusive-seclude")) {
        errno = 0;
        rc = renameatx_np(parent, source, parent, "journal-slot", rename_flags | RENAME_EXCL | RENAME_SECLUDE);
        error = errno;
        assert((rc == 0 && inode_at(parent, "journal-slot") == replaced) ||
               (rc == -1 && (error == EINVAL || error == ENOTSUP) && inode_at(parent, source) == replaced));
    } else if (!strcmp(name, "replacement-swap")) {
        errno = 0;
        rc = renameatx_np(parent, source, parent, "journal-slot", rename_flags | RENAME_SWAP);
        error = errno;
        assert(rc == 0 && inode_at(parent, source) == parked && inode_at(parent, "journal-slot") == replaced);
    } else {
        errno = 0;
        rc = renameatx_np(parent, source, parent, "journal-slot", rename_flags | RENAME_EXCL);
        error = errno;
        if (parked) {
            assert(rc == -1 && error == EEXIST && inode_at(parent, source) == replaced && inode_at(parent, "journal-slot") == parked);
        } else {
            assert(rc == 0 && inode_at(parent, source) == 0 && inode_at(parent, "journal-slot") == replaced);
        }
    }
    show(name, rc, error, expected.st_ino, replaced, inode_at(parent, source), inode_at(parent, "moved-aside"),
         inode_at(parent, "journal-slot"));
    close(opened);
    close(parent);
}

int main(int argc, char **argv) {
    assert(argc == 2);
    int root = open(argv[1], O_RDONLY | O_DIRECTORY | O_NOFOLLOW);
    struct statfs fs;
    assert(root >= 0 && fstatfs(root, &fs) == 0 && !strcmp(fs.f_fstypename, "apfs"));
    printf("filesystem=%s\n", fs.f_fstypename);
    scenario(root, "exclusive-original-name", "Levels");
    scenario(root, "exclusive-unicode-name", "Caf\xc3\xa9");
    scenario(root, "destination-collision", "Levels");
    scenario(root, "replacement-swap", "Levels");
    scenario(root, "exclusive-seclude", "Levels");
    scenario(root, "replacement-name-delete", "Levels");
    scenario(root, "open-descriptor-empty-remove", "Levels");
    scenario(root, "moved-object-id-delete", "Levels");
    close(root);
    return 0;
}
