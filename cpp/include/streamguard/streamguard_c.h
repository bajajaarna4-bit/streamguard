#pragma once

#include <stddef.h>
#include <stdint.h>

#if defined(_WIN32)
#define STREAMGUARD_API __declspec(dllexport)
#else
#define STREAMGUARD_API __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C" {
#endif

typedef struct sg_ac_t sg_ac_t;

typedef struct sg_match_c {
    size_t pattern_id;
    size_t end_offset;
    size_t length;
} sg_match_c;

STREAMGUARD_API sg_ac_t* sg_ac_create(void);
STREAMGUARD_API void sg_ac_destroy(sg_ac_t* ac);
STREAMGUARD_API void sg_ac_add_pattern(sg_ac_t* ac, const char* pattern, size_t len,
                                       size_t pattern_id);
STREAMGUARD_API void sg_ac_build(sg_ac_t* ac);
STREAMGUARD_API void sg_ac_reset(sg_ac_t* ac);
STREAMGUARD_API size_t sg_ac_feed(sg_ac_t* ac, const char* chunk, size_t len,
                                  sg_match_c* out_matches, size_t max_matches);

#ifdef __cplusplus
}
#endif
