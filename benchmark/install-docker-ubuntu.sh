#!/bin/bash

# Exit on error
set -e

# Update package index
echo "Updating package index..."
sudo apt-get update

# Install prerequisites
echo "Installing prerequisites..."
sudo apt-get install -y \
    apt-transport-https \
    ca-certificates \
    curl \
    gnupg \
    lsb-release

# Add Docker's official GPG key
echo "Adding Docker's GPG key..."
sudo mkdir -p /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg

# D-L2: verify the key fingerprint before trusting it. Docker Release (CE deb),
# fingerprint 9DC8 5822 9FC7 DD38 854A E2D8 8D81 803C 0EBF CD88. Fail closed on
# any mismatch instead of adding an unverified key to the apt trust store.
docker_key_fingerprint=$(sudo gpg --show-keys --with-fingerprint /etc/apt/keyrings/docker.gpg 2>/dev/null | tr -d ' \n' | grep -o '9DC858229FC7DD38854AE2D88D81803C0EBFCD88' || true)
if [ "$docker_key_fingerprint" != "9DC858229FC7DD38854AE2D88D81803C0EBFCD88" ]; then
    echo "ERROR: Docker GPG key fingerprint mismatch; refusing to continue" >&2
    exit 1
fi

# Set up the repository
echo "Setting up Docker repository..."
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# Update package index again
sudo apt-get update

# Install Docker Engine
echo "Installing Docker Engine..."
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

# Add current user to docker group and verify
# NOTE: membership in the docker group is effectively root on this host (any
# member can run a privileged container); only run this on a machine where
# that is acceptable.
echo "Adding current user to docker group..."
sudo usermod -aG docker $USER

# Verify group addition
if getent group docker | grep -q "\b${USER}\b"; then
    echo "Successfully added $USER to docker group"
else
    echo "Failed to add $USER to docker group. Retrying..."
    # Force group addition
    sudo gpasswd -a $USER docker
fi

# Print success message and instructions
echo "Docker installation completed successfully!"

# Start Docker service
echo "Starting Docker service..."
sudo systemctl start docker
sudo systemctl enable docker

# Verify Docker installation and service status
echo "Docker version:"
docker --version

echo "Docker Compose version:"
docker compose version
