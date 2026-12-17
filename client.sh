#!/usr/bin/env bash

ROS_DISTRO=noetic
IMAGE_NAME=epan/kinova:"${ROS_DISTRO}"
USERNAME=ros

CONTAINER_NAME="${IMAGE_NAME//[\/.]/-}"
CONTAINER_NAME="${CONTAINER_NAME/:/-}-ssh"

# Usage : ./client.sh          -> ouvre un shell dans le conteneur
#         ./client.sh --save   -> enregistre l'etat actuel dans l'image
if [[ "$1" == "--save" ]]; then
  docker tag "${IMAGE_NAME}" "${IMAGE_NAME}-backup" 2>/dev/null
  docker commit "${CONTAINER_NAME}" "${IMAGE_NAME}" && echo "Image ${IMAGE_NAME} mise a jour"
  exit $?
fi

EXEC_FLAGS=()
EXEC_FLAGS+=(-u "${USERNAME}")
EXEC_FLAGS+=(-e DISPLAY="${DISPLAY}")
EXEC_FLAGS+=(-e XAUTHORITY="${XAUTH}")

docker container exec -it "${EXEC_FLAGS[@]}" "${FWD_ARGS[@]}" "${CONTAINER_NAME}" /bin/bash