// arduino_sim: the speed a program has set on the pseudo-terminal, also one that is not in the old list
// of speeds (250000). In a file of its own: <asm/termbits.h> and <termios.h> cannot be used together.
#if defined(__linux__)
#include <asm/ioctls.h>
#include <asm/termbits.h>

extern "C" int ioctl(int fd, unsigned long request, ...);

int portSpeed(int fd) {
  termios2 tio;
  return ioctl(fd, TCGETS2, &tio) == 0 ? static_cast<int>(tio.c_ospeed) : 0;
}
#endif
