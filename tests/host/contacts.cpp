#include <cassert>
#include "Wire.h"
#include "MyMesh.h"

void roomServerExtensionBegin();
void roomServerExtensionLoop(MyMesh&);
MyMesh mesh;

void tick(unsigned ms = 10) {
  now += ms;
  roomServerExtensionLoop(mesh);
}

int main() {
  auto& a = Wire.reg[0x12];
  auto& b = Wire.reg[0x13];
  a = b = 0xff;
  roomServerExtensionBegin();
  assert(mesh.posts.empty());

  // A brief low pulse must not count towards the next stable transition.
  b = 0xfd; tick();
  b = 0xff; tick(40);
  b = 0xfd; tick(); tick(40);
  assert(mesh.posts.empty());
  tick();
  assert(mesh.posts.size() == 1 && mesh.posts.back() == "GPIO_PB1 shorted");

  a = 0xfe; tick(); tick(50);
  assert(mesh.posts.back() == "Service mode enabled");
  b = 0xff; tick(); tick(50);
  a = 0xff; tick();
  b = 0xfd; tick(40); tick(); tick(60);
  assert(mesh.posts.size() == 3 && mesh.posts.back() == "Service mode disabled");

  Wire.online = false;
  tick(); tick(4999);
  assert(Wire.probes == 1);
  tick(1);
  assert(Wire.probes == 2);
  Wire.reg[0] = Wire.reg[1] = Wire.reg[12] = Wire.reg[13] = 0;
  b = 0xff;
  Wire.online = true;
  tick(4999);
  assert(Wire.probes == 2);
  tick(1); tick(60);
  assert(Wire.probes == 3 && mesh.posts.size() == 3);
  assert(Wire.reg[0] == 127 && Wire.reg[1] == 127);
  assert(Wire.reg[12] == 127 && Wire.reg[13] == 127);
  b = 0xfb; tick(); tick(50);
  assert(mesh.posts.size() == 4 && mesh.posts.back() == "GPIO_PB2 shorted");
}
