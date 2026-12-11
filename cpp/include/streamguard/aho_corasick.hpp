#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <queue>
#include <string>
#include <string_view>
#include <vector>

namespace streamguard {

struct PatternMatch {
    std::size_t pattern_id{0};
    std::size_t end_offset{0};
    std::size_t length{0};
};

/// Byte-level streaming Aho-Corasick automaton.
/// Supports incremental feeding across arbitrary token boundaries in O(N) time.
class AhoCorasick {
public:
    AhoCorasick() { nodes_.emplace_back(); }

    void add_pattern(std::string_view pattern, std::size_t pattern_id) {
        if (pattern.empty()) {
            return;
        }
        std::size_t cur = 0;
        for (unsigned char ch : pattern) {
            if (nodes_[cur].next[ch] == kInvalid) {
                nodes_[cur].next[ch] = nodes_.size();
                nodes_.emplace_back();
            }
            cur = nodes_[cur].next[ch];
        }
        nodes_[cur].outputs.push_back({pattern_id, pattern.size()});
        built_ = false;
    }

    void build() {
        std::queue<std::size_t> q;
        for (std::size_t c = 0; c < 256; ++c) {
            std::size_t child = nodes_[0].next[c];
            if (child != kInvalid) {
                nodes_[child].fail = 0;
                q.push(child);
            } else {
                nodes_[0].next[c] = 0;
            }
        }
        while (!q.empty()) {
            std::size_t u = q.front();
            q.pop();
            for (std::size_t c = 0; c < 256; ++c) {
                std::size_t v = nodes_[u].next[c];
                if (v != kInvalid) {
                    std::size_t f = nodes_[nodes_[u].fail].next[c];
                    nodes_[v].fail = f;
                    nodes_[v].outputs.insert(nodes_[v].outputs.end(),
                                             nodes_[f].outputs.begin(),
                                             nodes_[f].outputs.end());
                    q.push(v);
                } else {
                    nodes_[u].next[c] = nodes_[nodes_[u].fail].next[c];
                }
            }
        }
        built_ = true;
    }

    void reset() noexcept {
        state_ = 0;
        offset_ = 0;
    }

    std::vector<PatternMatch> feed(std::string_view chunk) {
        if (!built_) {
            build();
        }
        std::vector<PatternMatch> matches;
        for (unsigned char ch : chunk) {
            state_ = nodes_[state_].next[ch];
            ++offset_;
            for (const auto& out : nodes_[state_].outputs) {
                matches.push_back(PatternMatch{out.id, offset_, out.len});
            }
        }
        return matches;
    }

private:
    static constexpr std::size_t kInvalid = static_cast<std::size_t>(-1);

    struct OutputEntry {
        std::size_t id;
        std::size_t len;
    };

    struct Node {
        std::array<std::size_t, 256> next;
        std::size_t fail{0};
        std::vector<OutputEntry> outputs;

        Node() { next.fill(kInvalid); }
    };

    std::vector<Node> nodes_;
    bool built_{false};
    std::size_t state_{0};
    std::size_t offset_{0};
};

}  // namespace streamguard
