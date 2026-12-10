#pragma once
#include <cstdint>
#include <cstring>
#include <cstdlib>
template <class T> T constrain(T v, T a, T b) { return v < a ? a : (v > b ? b : v); }
