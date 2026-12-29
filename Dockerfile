# The website: built once, served by nginx, which also passes /api on to the
# backend so the browser talks to one address only.
FROM node:20-alpine AS build
WORKDIR /site
COPY package.json package-lock.json ./
RUN npm ci
COPY index.html ./
COPY public public
COPY src src
# The forecast patterns the site shares with the backend
COPY backend/app/forecast_patterns.json backend/app/
ARG VITE_NOTICE=""
ENV VITE_API_BASE_URL="" VITE_NOTICE=$VITE_NOTICE
RUN npx vite build

FROM nginx:1.27-alpine
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /site/dist /usr/share/nginx/html
