# Week 3 ROS 实操手册：ROS 服务、TF、RViz、Gazebo 与 rosbag

> 小组：第五组
>
> 成员：江姜
>
> 系统环境：Ubuntu 20.04 LTS（VMware 虚拟机）
>
> ROS 版本：ROS Noetic
>
> 工作空间：`/home/eleanor/catkin_ws`
>
> ROS 功能包：`beginner_tutorials`

---

## ① 本周任务

### 1. 本周学习目标

本周围绕 ROS1 中的服务通信、坐标变换、RViz 可视化、Gazebo 仿真和 rosbag 数据回放完成以下内容：

1. 使用 Python 编写 ROS Service 服务端和客户端，完成两个整数相加的请求、处理和响应。
2. 建立以 `odom` 为根的 TF 树，发布 `odom -> base_link` 动态变换，以及车体到激光、IMU、相机和相机光学坐标系的静态变换。
3. 在 RViz 中分别使用 `odom` 和 `base_link` 作为 `Fixed Frame`，观察参考坐标系变化对可视化结果的影响。
4. 在 Gazebo Classic 11 中加载四轮机器人，使用键盘控制机器人运动，录制 `/cmd_vel`、`/odom`、`/tf` 和 `/clock`，最后关闭 Gazebo，仅使用 RViz 回放运动轨迹。

### 2. 任务要求与实际证据对应关系

| 任务 | 实际完成内容 | 最终证据 |
| --- | --- | --- |
| 任务 1 | `AddTwoInts.srv`、Python 服务端、Python 客户端、`package.xml` 和 `CMakeLists.txt` 配置 | `imgs/1.jpg`、服务接口文件、两个 Python 文件 |
| 任务 2 | `pose_to_tf.py` 发布 `odom -> base_link`；手动发布传感器静态 TF；生成 TF 树 | `imgs/2.jpg`、`frames.pdf`、`pose_to_tf.py` |
| 任务 3 | RViz 中分别设置 `Fixed Frame = odom` 和 `Fixed Frame = base_link`，Axes 的参考系均为 `camera_link` | `imgs/3.jpg`、`imgs/4.jpg` |
| 任务 4 | 四轮车 Xacro、Gazebo 世界、启动文件、键盘控制、带转弯路线录制、RViz 回放 | `imgs/5.jpg`、`imgs/6.jpg`、`imgs/7.jpg`、`bags/week3_turns.bag` |

### 3. 实验前环境检查

本次实际使用的工作空间不是 `~/Week2/catkin_ws`，而是：

```bash
/home/eleanor/catkin_ws
```

每个新终端都先执行：

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
```

检查 ROS 和相关功能包：

```bash
rosversion -d
rospack find beginner_tutorials
rospack find turtlesim
rospack find tf2_ros
rospack find rviz
rospack find gazebo_ros
rospack find gazebo_plugins
rospack find teleop_twist_keyboard
rospack find xacro
command -v dot
```

本次检查结果为：

- `rosversion -d` 输出 `noetic`；
- `beginner_tutorials` 位于 `/home/eleanor/catkin_ws/src/beginner_tutorials`；
- `gazebo_ros`、`gazebo_plugins`、`xacro` 和 `teleop_twist_keyboard` 均可以被找到；
- `dot` 可执行程序存在，可以用于生成 `frames.pdf`。

实验过程中 `teleop_twist_keyboard` 曾因网络 DNS 临时故障无法下载，恢复网络后安装成功：

```bash
sudo apt install ros-noetic-teleop-twist-keyboard
```

本次任务最终使用的时间设置为：

```bash
# 任务 1～3：使用系统时间
rosparam set /use_sim_time false

# 任务 4：Gazebo 和 rosbag 回放使用仿真时间
rosparam set /use_sim_time true
```

---

## ② 实现过程

### 0. 统一的终端准备方式

ROS 环境变量只对当前终端有效，因此每打开一个新终端，都重新执行：

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
```

本手册中的源码均位于：

```text
/home/eleanor/catkin_ws/src/beginner_tutorials
```

进入功能包目录：

```bash
cd ~/catkin_ws/src/beginner_tutorials
```

---

### 任务 1：编写 Python 服务端和客户端

#### 1.1 创建服务接口

实际文件：

```text
/home/eleanor/catkin_ws/src/beginner_tutorials/srv/AddTwoInts.srv
```

文件内容：

```srv
int64 a
int64 b
---
int64 sum
```

`---` 上方是请求字段，下方是响应字段。本服务接收两个 `int64` 整数，返回它们的和。

#### 1.2 配置 `package.xml` 和 `CMakeLists.txt`

`package.xml` 中加入消息生成和运行时依赖：

```xml
<build_depend>message_generation</build_depend>
<exec_depend>message_runtime</exec_depend>
```

在 `CMakeLists.txt` 中配置服务生成：

```cmake
find_package(catkin REQUIRED COMPONENTS
  rospy
  roscpp
  std_msgs
  message_generation
)

add_service_files(
  FILES
  AddTwoInts.srv
)

generate_messages(
  DEPENDENCIES
  std_msgs
)

catkin_package(
  CATKIN_DEPENDS
  rospy
  roscpp
  std_msgs
  message_runtime
)
```

同时安装 Python 节点：

```cmake
catkin_install_python(PROGRAMS
  scripts/add_two_ints_server.py
  scripts/add_two_ints_client.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)
```

实际项目中的其他编译配置保留不变，只在原有配置上进行合并。

#### 1.3 编写服务端

实际文件：

```text
/home/eleanor/catkin_ws/src/beginner_tutorials/scripts/add_two_ints_server.py
```

核心代码如下：

```python
#!/usr/bin/env python3

import rospy
from beginner_tutorials.srv import AddTwoInts, AddTwoIntsResponse


def handle_add_two_ints(request):
    result = request.a + request.b
    rospy.loginfo("request: %d + %d = %d", request.a, request.b, result)
    return AddTwoIntsResponse(sum=result)


def main():
    rospy.init_node("add_two_ints_server")
    rospy.Service("add_two_ints", AddTwoInts, handle_add_two_ints)
    rospy.loginfo("service /add_two_ints is ready")
    rospy.spin()


if __name__ == "__main__":
    main()
```

#### 1.4 编写客户端

实际文件：

```text
/home/eleanor/catkin_ws/src/beginner_tutorials/scripts/add_two_ints_client.py
```

核心代码如下：

```python
#!/usr/bin/env python3

import sys
import rospy
from beginner_tutorials.srv import AddTwoInts


def main():
    if len(sys.argv) != 3:
        print("usage: add_two_ints_client.py A B")
        return 1

    rospy.init_node("add_two_ints_client", anonymous=True)
    rospy.wait_for_service("add_two_ints")

    try:
        add_two_ints = rospy.ServiceProxy("add_two_ints", AddTwoInts)
        a = int(sys.argv[1])
        b = int(sys.argv[2])
        response = add_two_ints(a, b)
        print("Requesting: {} + {}".format(a, b))
        print("Response: {}".format(response.sum))
        return 0
    except (rospy.ServiceException, ValueError) as error:
        print("Service call failed: {}".format(error))
        return 1


if __name__ == "__main__":
    sys.exit(main())
```

给脚本添加执行权限：

```bash
cd ~/catkin_ws/src/beginner_tutorials
chmod +x scripts/add_two_ints_server.py scripts/add_two_ints_client.py
```

#### 1.5 编译并验证

终端 A：启动 ROS Master：

```bash
source /opt/ros/noetic/setup.bash
roscore
```

终端 B：编译工作空间并检查服务：

```bash
source /opt/ros/noetic/setup.bash
cd ~/catkin_ws
catkin_make
source devel/setup.bash
rosservice list | grep add_two_ints
```

终端 C：启动服务端：

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
rosrun beginner_tutorials add_two_ints_server.py
```

终端 D：启动客户端并计算 `12 + 30`：

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
rosrun beginner_tutorials add_two_ints_client.py 12 30
```

实际运行结果为：

```text
Requesting: 12 + 30
Response: 42
```

服务端同时打印了请求和计算结果。任务1结果截图：

![任务1服务端与客户端运行结果](../imgs/1.jpg)

---

### 任务 2：构建车体与传感器的三维 TF 树

#### 2.1 编写动态 TF 节点

实际文件：

```text
/home/eleanor/catkin_ws/src/beginner_tutorials/scripts/pose_to_tf.py
```

该节点订阅 TurtleSim 的 `/turtle1/pose`，将乌龟位姿转换为：

```text
odom -> base_link
```

关键实现为：

```python
#!/usr/bin/env python3

import rospy
import tf2_ros
from geometry_msgs.msg import TransformStamped
from tf.transformations import quaternion_from_euler
from turtlesim.msg import Pose


class PoseToTF:
    def __init__(self):
        self.broadcaster = tf2_ros.TransformBroadcaster()
        rospy.Subscriber("/turtle1/pose", Pose, self.pose_callback)

    def pose_callback(self, pose):
        transform = TransformStamped()
        transform.header.stamp = rospy.Time.now()
        transform.header.frame_id = "odom"
        transform.child_frame_id = "base_link"

        transform.transform.translation.x = pose.x
        transform.transform.translation.y = pose.y
        transform.transform.translation.z = 0.0

        quaternion = quaternion_from_euler(0.0, 0.0, pose.theta)
        transform.transform.rotation.x = quaternion[0]
        transform.transform.rotation.y = quaternion[1]
        transform.transform.rotation.z = quaternion[2]
        transform.transform.rotation.w = quaternion[3]

        self.broadcaster.sendTransform(transform)


def main():
    rospy.init_node("pose_to_tf")
    PoseToTF()
    rospy.loginfo("publishing TF: odom -> base_link")
    rospy.spin()


if __name__ == "__main__":
    main()
```

添加权限并重新编译：

```bash
cd ~/catkin_ws/src/beginner_tutorials
chmod +x scripts/pose_to_tf.py
cd ~/catkin_ws
catkin_make
source devel/setup.bash
```

启动动态 TF：

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
rosrun beginner_tutorials pose_to_tf.py
```

#### 2.2 发布静态传感器 TF

本次建立的目标关系为：

```text
odom
└── base_link
    ├── laser
    ├── imu_link
    └── camera_link
        └── camera_optical_frame
```

在独立终端中分别启动静态变换发布器：

```bash
source /opt/ros/noetic/setup.bash
rosrun tf2_ros static_transform_publisher \
  0 0 0 0 0 0 base_link laser
```

```bash
source /opt/ros/noetic/setup.bash
rosrun tf2_ros static_transform_publisher \
  0 0 0 0 0 0 base_link imu_link
```

```bash
source /opt/ros/noetic/setup.bash
rosrun tf2_ros static_transform_publisher \
  0.20 0 0.30 0 0 0 base_link camera_link
```

```bash
source /opt/ros/noetic/setup.bash
rosrun tf2_ros static_transform_publisher \
  0 0 0 -1.5708 0 -1.5708 camera_link camera_optical_frame
```

其中，相机相对于车体向前约 `0.20 m`，向上约 `0.30 m`。最后一个变换用于将普通相机坐标系转换为 ROS 常用的光学坐标系。

#### 2.3 查询 TF 并生成坐标树

查询 TF：

```bash
rosrun tf tf_echo odom base_link
rosrun tf tf_echo odom camera_optical_frame
rosrun tf tf_echo base_link camera_optical_frame
```

生成 TF 树：

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
cd ~/catkin_ws/src/beginner_tutorials
rosrun tf2_tools view_frames.py
```

执行完成后生成：

```text
/home/eleanor/catkin_ws/src/beginner_tutorials/frames.pdf
```

查看文件：

```bash
ls -lh frames.pdf
xdg-open frames.pdf
```

最终生成的树中包含 `odom`、`base_link`、`laser`、`imu_link`、`camera_link` 和 `camera_optical_frame`，父子关系正确。

![任务2 TF树与坐标变换查询](../imgs/2.jpg)

---

### 任务 3：在 RViz 中对比参考坐标系

启动 RViz：

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
rosparam set /use_sim_time false
rosrun rviz rviz
```

#### 3.1 第一组配置：`Fixed Frame = odom`

在 RViz 中完成：

1. `Global Options -> Fixed Frame` 设置为 `odom`；
2. 添加 `TF` 显示；
3. 添加 `Axes` 显示；
4. 设置 `Axes -> Reference Frame = camera_link`；
5. 调整坐标轴长度，使相机坐标系清楚可见；
6. 控制 TurtleSim 移动和转向，观察 `base_link` 和 `camera_link` 相对于 `odom` 的变化。

此时 `odom` 是固定参考坐标系，车体和相机坐标系随运动改变位置和方向。

![任务3以odom为Fixed Frame](../imgs/3.jpg)

#### 3.2 第二组配置：`Fixed Frame = base_link`

1. 将 `Global Options -> Fixed Frame` 改为 `base_link`；
2. 保持 `TF` 和 `Axes` 显示；
3. `Axes -> Reference Frame` 仍设置为 `camera_link`；
4. 再次观察坐标轴关系。

此时 `base_link` 成为固定参考，车体坐标系相对画面固定，`camera_link` 主要体现相对于车体的安装关系，而 `odom` 位于车体运动轨迹的上游。

![任务3以base_link为Fixed Frame](../imgs/4.jpg)

---

### 任务 4：构建四轮仿真车、录制并回放运动

#### 4.1 编写四轮车 Xacro

实际文件：

```text
/home/eleanor/catkin_ws/src/beginner_tutorials/urdf/four_wheel_robot.xacro
```

该 Xacro 包含：

- `base_link` 车体；
- `front_left_wheel_link`、`front_right_wheel_link`；
- `rear_left_wheel_link`、`rear_right_wheel_link`；
- 四个连续旋转关节；
- `libgazebo_ros_skid_steer_drive.so` 四轮滑移驱动插件；
- `/cmd_vel` 速度指令话题；
- `/odom` 里程计话题；
- `odom` 和 `base_link` 坐标系。

检查 Xacro 是否能展开：

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
rosrun xacro xacro \
  ~/catkin_ws/src/beginner_tutorials/urdf/four_wheel_robot.xacro \
  > /tmp/four_wheel_robot.urdf
check_urdf /tmp/four_wheel_robot.urdf
```

实际检查结果为：

```text
robot name is: four_wheel_robot
---------- Successfully Parsed XML ----------
root Link: base_link has 4 child(ren)
```

#### 4.2 编写 Gazebo 世界文件

实际文件：

```text
/home/eleanor/catkin_ws/src/beginner_tutorials/worlds/week3.world
```

最初使用 `model://ground_plane` 和 `model://sun` 时，Gazebo 尝试从网络获取模型，出现了：

```text
Could not resolve host: fuel.ignitionrobotics.org
Could not resolve host: fuel.gazebosim.org
```

因此将世界文件改为自包含形式，直接在文件中定义地面和光源，减少对网络模型库的依赖。实际世界文件的核心结构为：

```xml
<?xml version="1.0"?>
<sdf version="1.6">
  <world name="week3">
    <gravity>0 0 -9.8</gravity>

    <physics name="default_physics" type="ode">
      <max_step_size>0.001</max_step_size>
      <real_time_factor>1</real_time_factor>
      <real_time_update_rate>1000</real_time_update_rate>
    </physics>

    <light name="sun" type="directional">
      <cast_shadows>true</cast_shadows>
      <pose>0 0 10 0 0 0</pose>
      <diffuse>0.8 0.8 0.8 1</diffuse>
      <specular>0.2 0.2 0.2 1</specular>
      <direction>-0.5 0.1 -0.9</direction>
    </light>

    <model name="ground_plane">
      <static>true</static>
      <link name="link">
        <collision name="collision">
          <geometry>
            <plane>
              <normal>0 0 1</normal>
              <size>100 100</size>
            </plane>
          </geometry>
        </collision>
        <visual name="visual">
          <geometry>
            <plane>
              <normal>0 0 1</normal>
              <size>100 100</size>
            </plane>
          </geometry>
        </visual>
      </link>
    </model>
  </world>
</sdf>
```

#### 4.3 编写 Gazebo 启动文件

实际文件：

```text
/home/eleanor/catkin_ws/src/beginner_tutorials/launch/week3_gazebo.launch
```

启动文件负责：

1. 启动 Gazebo 空世界；
2. 设置 `/use_sim_time=true`；
3. 使用 Xacro 生成 `robot_description`；
4. 通过 `spawn_model` 将四轮车加载到 Gazebo。

实际启动：

```bash
cd ~/catkin_ws
catkin_make
source devel/setup.bash
```

#### 4.4 启动 Gazebo 并检查模型

终端 A：

```bash
source /opt/ros/noetic/setup.bash
roscore
```

终端 B：

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
roslaunch beginner_tutorials week3_gazebo.launch
```

Gazebo 成功打开并显示四轮车后，可以检查话题：

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
rostopic list | grep -E '^/(cmd_vel|odom|tf|tf_static|clock)$'
rostopic info /cmd_vel
```

实际检查时，`/cmd_vel` 的连接关系为：

```text
Publisher: /teleop_twist_keyboard
Subscriber: /gazebo
```

这说明键盘控制程序发布的速度指令已经连接到 Gazebo 四轮车插件。

![任务4 Gazebo中四轮车模型](../imgs/5.jpg)

#### 4.5 使用键盘控制小车

终端 C：

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
rosrun teleop_twist_keyboard teleop_twist_keyboard.py
```

键盘控制终端必须获得焦点。实际使用的按键为：

| 按键 | 作用 |
| --- | --- |
| `i` | 向前行驶 |
| `,` | 向后行驶 |
| `u` | 向前并向左转 |
| `o` | 向前并向右转 |
| `j` | 原地左转 |
| `l` | 原地右转 |
| `k` | 停止 |
| `Ctrl+C` | 退出键盘控制程序 |

为了让路线在 RViz 中更明显，实际录制时使用了如下路线：

```text
i -> u -> i -> o -> i -> k
```

即：先直行，再左转，再直行，再右转，最后直行并停车。

#### 4.6 录制带转弯的 rosbag

本次最终使用的 bag 文件为：

```text
/home/eleanor/Week3/bags/week3_turns.bag
```

先创建目录：

```bash
mkdir -p ~/Week3/bags
```

在小车运动前启动录制：

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
rosbag record -O ~/Week3/bags/week3_turns \
  /cmd_vel /odom /tf /tf_static /clock
```

录制期间执行：

```text
i -> u -> i -> o -> i -> k
```

按下 `k` 停车后，在录包终端按 `Ctrl+C` 停止录制。

检查文件：

```bash
ls -lh ~/Week3/bags/week3_turns.bag
rosbag info ~/Week3/bags/week3_turns.bag
```

实际结果如下：

| 项目 | 实际结果 |
| --- | --- |
| 文件 | `/home/eleanor/Week3/bags/week3_turns.bag` |
| 版本 | `2.0` |
| 录制时长 | `3:33`，约 `213 s` |
| 文件大小 | `32.2 MB` |
| 消息总数 | `256156` |
| `/clock` | `213338` 条 |
| `/cmd_vel` | `170` 条 |
| `/odom` | `213338` 条 |
| `/tf` | `21314` 条 |

本次实际 bag 中没有形成单独的 `/tf_static` 话题，因此最终以 `rosbag info` 的实际输出为准，不能在报告中虚构 `/tf_static` 消息数量。

![任务4 rosbag信息](../imgs/6.jpg)

#### 4.7 关闭 Gazebo，仅使用 RViz 回放

回放前按以下顺序操作：

1. 在键盘控制终端按 `Ctrl+C`，停止键盘控制；
2. 在 Gazebo 启动终端按 `Ctrl+C`，关闭 Gazebo；
3. 保留 `roscore` 运行；
4. 设置仿真时间：

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
rosparam set /use_sim_time true
```

启动 RViz：

```bash
rosrun rviz rviz
```

RViz 配置如下：

- `Global Options -> Fixed Frame`：`odom`；
- 添加 `TF` 显示；
- 添加 `Odometry` 显示；
- `Odometry -> Topic`：`/odom`；
- `Odometry -> Keep`：`100`；
- `Odometry -> Shape`：`Arrow`；
- 取消勾选 `Odometry -> Covariance`。

取消 `Covariance` 的原因是本次 `/odom` 消息中包含非常大的协方差数值。如果继续显示协方差，RViz 会出现覆盖整个视野的黄色区域，影响轨迹观察。

在另一个终端中播放 bag：

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
rosbag play --clock --pause ~/Week3/bags/week3_turns.bag
```

在 rosbag 终端按空格开始播放，播放十几秒后再次按空格暂停。为了让转弯路线清楚可见，RViz 中将视角调整为俯视视角，并适当缩小画面。

实际过程中曾遇到 RViz 报错：

```text
Error in XmlRpcClient::writeRequest: write error (Connection refused)
```

原因是 `roscore` 被关闭。重新启动：

```bash
source /opt/ros/noetic/setup.bash
roscore
```

然后重新启动 RViz 和 rosbag 播放即可。

最终 RViz 中可以看到一条有明显转弯的 Odometry 箭头轨迹，Gazebo 已经关闭，说明轨迹数据来自 rosbag，而不是正在运行的 Gazebo。

![任务4关闭Gazebo后的RViz回放](../imgs/7.jpg)

#### 4.8 任务 4 中实际遇到的问题及解决

**问题一：Gazebo 重复启动，提示实体已经存在。**

错误现象：

```text
SpawnModel Failure - entity already exists
```

解决方法：先停止旧 Gazebo 进程，再重新启动：

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
rosnode kill /gazebo /gazebo_gui
rosnode cleanup
```

如果节点仍然残留，检查进程：

```bash
ps -ef | grep -E "gzserver|gzclient|roslaunch" | grep -v grep
```

确认是旧任务进程后再结束对应进程，最后重新执行 `roslaunch`。

**问题二：Gazebo 尝试访问在线模型库。**

由于网络 DNS 无法解析 Gazebo Fuel 地址，使用外部 `model://` 模型会失败。解决方法是使用自包含的 `week3.world`，直接在世界文件中定义地面和光源。

**问题三：RViz 中出现大面积黄色区域。**

这是 Odometry 协方差可视化造成的，并非路线错误。取消：

```text
Odometry -> Covariance
```

即可恢复正常的轨迹显示。

---

### 5. 最终文件集中整理

为了便于提交，最终将除截图和 Markdown 文档以外的文件集中到：

```text
/home/eleanor/Week3
```

整理命令：

```bash
mkdir -p ~/Week3/srv ~/Week3/scripts ~/Week3/urdf \
  ~/Week3/worlds ~/Week3/launch ~/Week3/bags

cp -p ~/catkin_ws/src/beginner_tutorials/srv/AddTwoInts.srv \
  ~/Week3/srv/

cp -p ~/catkin_ws/src/beginner_tutorials/scripts/add_two_ints_server.py \
  ~/Week3/scripts/
cp -p ~/catkin_ws/src/beginner_tutorials/scripts/add_two_ints_client.py \
  ~/Week3/scripts/
cp -p ~/catkin_ws/src/beginner_tutorials/scripts/pose_to_tf.py \
  ~/Week3/scripts/

cp -p ~/catkin_ws/src/beginner_tutorials/package.xml ~/Week3/
cp -p ~/catkin_ws/src/beginner_tutorials/CMakeLists.txt ~/Week3/
cp -p ~/catkin_ws/src/beginner_tutorials/frames.pdf ~/Week3/

cp -p ~/catkin_ws/src/beginner_tutorials/urdf/four_wheel_robot.xacro \
  ~/Week3/urdf/
cp -p ~/catkin_ws/src/beginner_tutorials/worlds/week3.world \
  ~/Week3/worlds/
cp -p ~/catkin_ws/src/beginner_tutorials/launch/week3_gazebo.launch \
  ~/Week3/launch/
```

最终文件结构为：

```text
/home/eleanor/Week3/
├── CMakeLists.txt
├── package.xml
├── frames.pdf
├── srv/
│   └── AddTwoInts.srv
├── scripts/
│   ├── add_two_ints_client.py
│   ├── add_two_ints_server.py
│   └── pose_to_tf.py
├── urdf/
│   └── four_wheel_robot.xacro
├── worlds/
│   └── week3.world
├── launch/
│   └── week3_gazebo.launch
└── bags/
    ├── week3_four_wheel.bag
    └── week3_turns.bag
```

其中 `week3_four_wheel.bag` 是之前录制的直线路线备份，最终任务4应优先提交带明显转弯路线的：

```text
bags/week3_turns.bag
```

---

## ③ 结果展示

### 1. 任务1：ROS Service 请求与响应

客户端发送两个整数，服务端完成加法并返回结果。实际测试 `12 + 30` 得到 `42`。

![任务1服务端与客户端运行结果](../imgs/1.jpg)

### 2. 任务2：TF 树和坐标变换

最终 TF 树关系如下：

```text
odom
└── base_link
    ├── laser
    ├── imu_link
    └── camera_link
        └── camera_optical_frame
```

生成的 `frames.pdf` 已复制到 `/home/eleanor/Week3/frames.pdf`。

![任务2 TF树与坐标变换查询](../imgs/2.jpg)

### 3. 任务3：RViz 参考坐标系对比

第一组使用 `odom` 作为固定参考系，观察车体和相机随运动变化；第二组使用 `base_link` 作为固定参考系，观察相机相对于车体的安装关系。

![任务3以odom为Fixed Frame](../imgs/3.jpg)

![任务3以base_link为Fixed Frame](../imgs/4.jpg)

### 4. 任务4：Gazebo、rosbag 和 RViz 回放

Gazebo 中成功加载四轮车并建立 `/cmd_vel` 到 `/gazebo` 的连接：

![任务4 Gazebo中四轮车模型](../imgs/5.jpg)

最终录制的带转弯路线 bag 信息：

```text
path: /home/eleanor/Week3/bags/week3_turns.bag
duration: 3:33 (213s)
size: 32.2 MB
messages: 256156
```

![任务4 rosbag信息](../imgs/6.jpg)

关闭 Gazebo 后，使用 `rosbag play --clock` 回放，在 RViz 中显示出有明显转弯的 Odometry 轨迹：

![任务4关闭Gazebo后的RViz回放](../imgs/7.jpg)

---

## ④ 感悟心得

### 1. 本周收获

本周完整实践了 ROS 中从通信接口、坐标变换到仿真回放的一条完整流程。任务1中，服务端和客户端不是持续发布话题，而是通过一次请求和一次响应完成通信，这加深了我对 ROS Service 与 Topic 区别的理解。

任务2中，`odom -> base_link` 是随机器人运动变化的动态 TF，而传感器相对于车体的安装关系属于静态 TF。通过生成 `frames.pdf`，可以直观看到各个坐标系之间的父子关系，也认识到 TF 树中每个坐标系必须有明确且唯一的父坐标系。

任务3中，修改 RViz 的 `Fixed Frame` 后，同一个坐标系在画面中的表现会发生变化。`odom` 适合观察全局运动，`base_link` 适合观察机器人自身和传感器之间的相对关系。

任务4中，Xacro、Gazebo 插件、键盘速度指令、里程计、TF 和 rosbag 连接成了一个完整的仿真系统。最终通过关闭 Gazebo 后回放 bag，验证了运动轨迹数据可以脱离仿真环境单独复现。

### 2. 踩坑记录

本次主要遇到了以下问题：

1. 一开始使用 `model://ground_plane` 和 `model://sun` 时，Gazebo 由于无法解析 Fuel 域名而启动失败。后来将地面和光源直接写入 world 文件，解决了网络依赖问题。
2. Gazebo 重复启动时出现 `entity already exists`，说明旧的 `gzserver` 或 ROS 节点仍然存在。通过检查进程、结束旧进程和执行 `rosnode cleanup` 解决。
3. RViz 回放时曾因为 `roscore` 被关闭而出现 `Connection refused`。重新启动 ROS Master 后，按照“先 roscore、再 RViz、最后 rosbag”的顺序恢复正常。
4. RViz 中的 Odometry 协方差数值过大，导致黄色区域覆盖画面。取消 `Covariance` 显示后，轨迹恢复清晰。
5. 键盘控制按键没有反应时，原因是键盘控制终端没有获得焦点。点击终端后使用英文小写按键即可控制机器人。

### 3. 后续计划

后续可以继续完善机器人模型，例如增加激光雷达、IMU 或相机的真实传感器插件，并在 RViz 中显示激光扫描、点云或图像数据。同时可以尝试使用更复杂的 Gazebo 世界和导航算法，让机器人按照目标点自动规划路线，而不仅仅依靠键盘控制。

### 4. 提交前需要补充或核对的内容

以下是提交前最后需要人工确认的项目：

- [ ] 将 `组五_江姜_week3_final.md` 复制或保存到最终作业目录；
- [ ] 确认 Markdown 中的图片相对路径均为 `../imgs/1.jpg`～`../imgs/7.jpg`；
- [ ] 确认 Windows 作业目录的 `imgs` 文件夹中存在 `1.jpg`、`2.jpg`、`3.jpg`、`4.jpg`、`5.jpg`、`6.jpg`、`7.jpg`；
- [ ] 确认 `6.jpg` 使用的是新的 `week3_turns.bag` 信息，而不是之前的直线路线 bag 信息；
- [ ] 确认 `7.jpg` 中已经关闭 Gazebo，RViz 中能看出带转弯的 Odometry 轨迹；
- [ ] 确认最终提交的 bag 是 `bags/week3_turns.bag`；
- [ ] 如果老师要求填写学号、班级、姓名或 GitHub 仓库地址，再补充到文档开头；
- [ ] 如果老师要求提交整个工程目录，则提交 `/home/eleanor/Week3` 中的源代码、配置文件、`frames.pdf` 和 `week3_turns.bag`，不要把截图和 Markdown 文件混入代码目录；
- [ ] 检查最终 Markdown 能否正常显示所有图片和代码块。

