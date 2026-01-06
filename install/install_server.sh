#!/bin/bash
set -euo pipefail

if [ "$#" -ne 1 ]; then
    echo "Usage: $0 <port>"
    exit 1
fi

if ! command -v docker >/dev/null 2>&1; then
	echo "missing docker... installing"

	if command -v apt >/dev/null 2>&1; then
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
	else		
		sudo yum update -y
		sudo yum install -y docker
		sudo systemctl start docker
		sudo systemctl enable docker
	fi
	echo "---testing docker---"
	sudo docker run hello-world
fi

container=$(sudo docker ps -aq -f name=^cryptdb$)
if [ -n "$container" ]; then
    sudo docker rm -f "$container"
fi

echo "---starting cryptdb container---"
#sudo docker run -d --name cryptdb -p 3306:3306 ir0cn/cryptdb
sudo docker run -d --name cryptdb -p $1:3306 ir0cn/cryptdb

echo "---making server available from the outside---"

sudo docker exec cryptdb \
    sed -i 's/^bind-address\s*=.*/bind-address = 0.0.0.0/' /etc/mysql/mysql.conf.d/mysqld.cnf
sudo docker exec cryptdb service mysql restart

sudo docker exec cryptdb \
    mysql -uroot -pletmein -e "GRANT ALL PRIVILEGES ON *.* TO 'root'@'%' IDENTIFIED BY 'letmein'; FLUSH PRIVILEGES;"

sudo docker ps
