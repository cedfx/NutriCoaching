cd ~
sudo rm -rf /tmp/NutriCoaching_local
mkdir -p /tmp/NutriCoaching_local
cp -r ~/pCloudDrive/NutriCoaching/. /tmp/NutriCoaching_local/
cd /tmp/NutriCoaching_local
sudo docker compose down
sudo docker compose up --build