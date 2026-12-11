#include "streamguard/streamguard_c.h"

#include <algorithm>
#include <string_view>

#include "streamguard/aho_corasick.hpp"

struct sg_ac_t {
    streamguard::AhoCorasick impl;
};

extern "C" {

sg_ac_t* sg_ac_create(void) {
    return new sg_ac_t();
}

void sg_ac_destroy(sg_ac_t* ac) {
    delete ac;
}

void sg_ac_add_pattern(sg_ac_t* ac, const char* pattern, size_t len, size_t pattern_id) {
    if (!ac || !pattern) {
        return;
    }
    ac->impl.add_pattern(std::string_view(pattern, len), pattern_id);
}

void sg_ac_build(sg_ac_t* ac) {
    if (ac) {
        ac->impl.build();
    }
}

void sg_ac_reset(sg_ac_t* ac) {
    if (ac) {
        ac->impl.reset();
    }
}

size_t sg_ac_feed(sg_ac_t* ac, const char* chunk, size_t len, sg_match_c* out_matches,
                  size_t max_matches) {
    if (!ac || !chunk) {
        return 0;
    }
    auto matches = ac->impl.feed(std::string_view(chunk, len));
    const size_t count = std::min(matches.size(), max_matches);
    for (size_t i = 0; i < count; ++i) {
        out_matches[i] = sg_match_c{matches[i].pattern_id, matches[i].end_offset, matches[i].length};
    }
    return matches.size();
}

}  // extern "C"
