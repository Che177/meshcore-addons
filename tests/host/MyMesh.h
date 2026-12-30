#pragma once
#include <string>
#include <vector>
struct MyMesh {
  std::vector<std::string> posts;
  void addSystemPost(const char* text) { posts.emplace_back(text); }
};
