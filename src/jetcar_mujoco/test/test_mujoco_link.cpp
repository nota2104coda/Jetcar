// Task 2.1: the C++ build links against the venv's MuJoCo and can compile a model.
#include <gtest/gtest.h>
#include <mujoco/mujoco.h>
#include <cstring>

TEST(MujocoLink, VersionMatchesHeader) {
  EXPECT_EQ(mj_version(), mjVERSION_HEADER);
}

TEST(MujocoLink, CompilesAModel) {
  char err[500] = "";
  mjSpec* spec = mj_parseXMLString("<mujoco><worldbody><geom type='sphere' size='.1'/></worldbody></mujoco>",
                                   nullptr, err, sizeof(err));
  ASSERT_NE(spec, nullptr) << err;
  mjModel* m = mj_compile(spec, nullptr);
  ASSERT_NE(m, nullptr);
  EXPECT_EQ(m->ngeom, 1);
  mj_deleteModel(m);
  mj_deleteSpec(spec);
}
