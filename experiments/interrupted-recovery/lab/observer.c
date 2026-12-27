#define _GNU_SOURCE
#include <sys/ptrace.h>
#include <linux/ptrace.h>
#include <sys/wait.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <signal.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>
struct op {int tid,nr; long off,len; } ops[1024];
int main(int argc,char **argv){
 int commit=0;
 for(int i=1;i<argc;i++) if(!strcmp(argv[i],"-commit"))commit=1;
 if(!commit){execv("/usr/bin/xorriso",argv);return 111;}
 struct stat target;
 assert(!stat(getenv("MARSCOM_TARGET"),&target)&&S_ISREG(target.st_mode));
 long threshold=atol(getenv("LIMIT")),total=0;
 FILE *log=fopen(getenv("TRACE"),"wx");assert(log);
 setbuf(log,NULL);
 int pid=fork(),st;
 assert(pid>=0);
 if(!pid){ptrace(PTRACE_TRACEME,0,0,0);raise(SIGSTOP);execv("/usr/bin/xorriso",argv);_exit(127);}
 waitpid(pid,&st,0);assert(!ptrace(PTRACE_SETOPTIONS,pid,0,PTRACE_O_TRACECLONE|PTRACE_O_TRACESYSGOOD|PTRACE_O_EXITKILL));
 ptrace(PTRACE_SYSCALL,pid,0,0);
 int tid,aborted=0;
 while((tid=waitpid(-1,&st,__WALL))>0){
  if(WIFEXITED(st)||WIFSIGNALED(st)){
   if(tid==pid){fprintf(log,"exit %d total %ld\n",st,total);return WIFEXITED(st)?WEXITSTATUS(st):128+WTERMSIG(st);}continue;
  }
  int sig=WSTOPSIG(st);
  if(sig==(SIGTRAP|128)){
   struct ptrace_syscall_info info;
   assert(ptrace(PTRACE_GET_SYSCALL_INFO,tid,sizeof info,&info)>0);
   struct op *o=ops;while(o<ops+1024&&o->tid&&o->tid!=tid)o++;
   assert(o<ops+1024);o->tid=tid;
   if(info.op==PTRACE_SYSCALL_INFO_ENTRY){
    int n=info.entry.nr,fd=info.entry.args[0];o->nr=0;
    if(n==SYS_write||n==SYS_pwrite64||n==SYS_fsync||n==SYS_fdatasync||n==SYS_writev||n==SYS_pwritev||n==SYS_ftruncate||n==SYS_pwritev2){
     char path[128];struct stat s;
     sprintf(path,"/proc/%d/fd/%d",tid,fd);
     if(!stat(path,&s)&&s.st_dev==target.st_dev&&s.st_ino==target.st_ino){
      sprintf(path,"/proc/%d/fdinfo/%d",tid,fd);
      FILE *f=fopen(path,"r");assert(f&&fscanf(f,"pos: %ld",&o->off)==1);fclose(f);
      if(n==SYS_pwrite64||n==SYS_pwritev||n==SYS_pwritev2)o->off=info.entry.args[3];
      o->nr=n;o->len=info.entry.args[2];
      if(threshold<0&&total>0&&o->off==0&&(n==SYS_write||n==SYS_pwrite64)){
       fprintf(log,"kill-before-metadata %ld %ld\n",o->off,total);aborted=1;
      }
     }
    }
   } else if(info.op==PTRACE_SYSCALL_INFO_EXIT&&o->nr){
    long ret=info.exit.rval;
    if(ret>0)total+=ret;
    fprintf(log,"io %d %d %ld %ld %ld %ld\n",tid,o->nr,o->off,o->len,ret,total);
    if(threshold>0&&total>=threshold)aborted=1;
    o->nr=0;
   }
   sig=0;
  }else if(sig==SIGTRAP||sig==SIGSTOP)sig=0;
  if(aborted)kill(pid,SIGKILL);
  ptrace(PTRACE_SYSCALL,tid,0,sig);
 }
 return 112;
}
