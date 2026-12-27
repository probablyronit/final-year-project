FROM node:22-bookworm-slim
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
ENV API_ORIGIN=http://api:8000 NEXT_TELEMETRY_DISABLED=1
RUN npm run build -- --webpack
CMD ["npm","start","--","-H","0.0.0.0"]
