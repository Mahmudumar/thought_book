// Ranked note search. Python passes already case-folded UTF-8 text.
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include <algorithm>
#include <sstream>
#include <string>
#include <vector>

static int count(const std::string& text, const std::string& word) {
    int n = 0;
    for (auto p = text.find(word); p != std::string::npos; p = text.find(word, p + word.size())) ++n;
    return n;
}

// Every query word must appear. Title hits weigh 10x body hits.
std::vector<size_t> rank(const std::string& query,
                         const std::vector<std::string>& titles,
                         const std::vector<std::string>& bodies) {
    std::istringstream in(query);
    std::vector<std::string> words;
    for (std::string w; in >> w;) words.push_back(w);

    std::vector<std::pair<int, size_t>> hits;
    for (size_t i = 0; i < titles.size() && i < bodies.size(); ++i) {
        int score = 0;
        bool all = true;
        for (const auto& w : words) {
            int s = 10 * count(titles[i], w) + count(bodies[i], w);
            if (!s) { all = false; break; }
            score += s;
        }
        if (all) hits.emplace_back(score, i);
    }
    std::stable_sort(hits.begin(), hits.end(),
                     [](const auto& a, const auto& b) { return a.first > b.first; });
    std::vector<size_t> out;
    for (const auto& h : hits) out.push_back(h.second);
    return out;
}

PYBIND11_MODULE(tb_search, m) { m.def("rank", &rank); }
