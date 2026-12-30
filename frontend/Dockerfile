FROM nginx:alpine

COPY index.html config.js /usr/share/nginx/html/
COPY write-config.sh /docker-entrypoint.d/40-write-config.sh
RUN chmod +x /docker-entrypoint.d/40-write-config.sh

# nginx listens on 80; Cloud Run is told to use port 80 in the deploy step
EXPOSE 80
