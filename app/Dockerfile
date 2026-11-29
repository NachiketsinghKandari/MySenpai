# MySenpai web: Vite build served by nginx, which also proxies /api and /ws.
FROM node:22-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# Empty means same origin: the browser calls /api and /ws on this server and
# nginx forwards them to the api container. No host name is baked in, so the
# same image works on localhost, a LAN address or a real domain.
ARG VITE_API_BASE=""
ENV VITE_API_BASE=$VITE_API_BASE

RUN npm run build

FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80
