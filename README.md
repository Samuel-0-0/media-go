# media-go

```
docker run -d \
  --name media-go \
  --restart unless-stopped \
  --pids-limit 2048 \
  -p 8080:80 \
  -p 8443:443 \
  -e TZ=Asia/Shanghai \
  -e DATA_DIR=/data \
  -v !!!YOUR!!!/data:/data:rw \
  ghcr.io/samuel-0-0/media-go:latest
  ```
