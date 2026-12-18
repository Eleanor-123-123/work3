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
