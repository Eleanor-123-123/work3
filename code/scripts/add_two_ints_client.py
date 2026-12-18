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
