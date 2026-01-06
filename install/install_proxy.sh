#!/bin/bash

if [ "$#" -ne 4 ]; then
    echo "Usage: $0 <container-name> <proxy-port> <server-address> <server-port>"
    exit 1
fi


set -euo pipefail

if ! command -v docker >/dev/null 2>&1; then
echo "missing docker... installing"
    
echo "---adding docker apt source---"
sudo apt update
sudo apt install ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

# Add the repository to Apt sources:
sudo tee /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Signed-By: /etc/apt/keyrings/docker.asc
EOF

sudo apt update

echo "---installing docker---"
sudo apt install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

echo "---testing docker---"
sudo docker run hello-world

fi

name="$1"

container=$(sudo docker ps -aq -f "name=^${name}$")
if [ -n "$container" ]; then
    sudo docker rm -f "$container"
fi

echo "---starting cryptdb container---"
sudo docker run -d --name ${name} -p $2:3399 ir0cn/cryptdb


echo "---stoping mysql database---"
sudo docker exec cryptdb service mysql stop

echo "---making proxy available from the outside---"
sudo docker exec ${name} \
  sed -i \
  -e 's/proxy-address = 127\.0\.0\.1:3399/proxy-address = 0.0.0.0:3399/' \
  -e "s/proxy-backen-addresses = 127\.0\.0\.1:3306/proxy-backend-addresses = $3:$4/" \
  /opt/cryptdb/mysql-proxy.cnf
  
echo "---starting proxy---"
sleep 1
sudo docker exec ${name} mkdir /opt/cryptdb/shadow
sudo docker exec -d ${name} bash -c "export PATH=/opt/cryptdb/mysql-src/mysql-proxy-0.8.5/bin:\$PATH && ./cdbserver.sh"

sudo docker ps

sudo docker exec ${name} ps -ef


