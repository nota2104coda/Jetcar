// mujoco_sim_node: MuJoCo simulation of the Jetcar (specs/mujoco-sim/design.md, component 3).
// Task 2.1 placeholder: prints the linked MuJoCo version. The sim loop arrives in phase 4.
#include <mujoco/mujoco.h>
#include <rclcpp/rclcpp.hpp>

int main(int argc, char** argv) {
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("mujoco_sim_node");
  RCLCPP_INFO(node->get_logger(), "MuJoCo %s (placeholder node, task 2.1)", mj_versionString());
  rclcpp::shutdown();
  return 0;
}
