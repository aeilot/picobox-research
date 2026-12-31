/* Turn transparent huge pages off for one process tree, so that "pages written" is counted in 4 KiB pages. gcc -static -O1 -o out/nothp nothp.c */
#include <sys/prctl.h>
#include <unistd.h>
int main(int c, char **v) { return prctl(PR_SET_THP_DISABLE, 1, 0, 0, 0) || execvp(v[1], v + 1); }
