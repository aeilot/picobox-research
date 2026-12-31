// Time fork() of a process holding N MB of touched anonymous memory, with or without THP.
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1e3+t.tv_nsec/1e6;}
int main(int c,char**v){
  size_t mb=atol(v[1]); int thp=atoi(v[2]); size_t n=mb<<20;
  char*p=mmap(0,n,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
  madvise(p,n,thp?MADV_HUGEPAGE:MADV_NOHUGEPAGE);
  for(size_t i=0;i<n;i+=4096)p[i]=1;
  FILE*f=fopen("/proc/self/smaps_rollup","r");char l[256];long ahp=0;
  while(fgets(l,256,f))if(!strncmp(l,"AnonHugePages:",14))ahp=atol(l+14);fclose(f);
  double best=1e9,sum=0;int R=10;
  for(int r=0;r<R;r++){double t0=now();pid_t k=fork();if(!k)_exit(0);double t=now()-t0;waitpid(k,0,0);sum+=t;if(t<best)best=t;}
  printf("%5zu MB thp=%d AnonHuge=%ld MB  fork mean=%.2f ms min=%.2f ms\n",mb,thp,ahp>>10,sum/R,best);
}
