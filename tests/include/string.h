/* Minimal freestanding string.h for building riscv-tests env/v with clang (no libc). */
#pragma once
#include <stddef.h>
void *memcpy(void *dest, const void *src, size_t len);
void *memset(void *dest, int byte, size_t len);
int   memcmp(const void *s1, const void *s2, size_t n);
size_t strlen(const char *s);
size_t strnlen(const char *s, size_t n);
int   strcmp(const char *s1, const char *s2);
char *strcpy(char *dest, const char *src);
