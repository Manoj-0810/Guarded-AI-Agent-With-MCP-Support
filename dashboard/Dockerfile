FROM node:18-alpine

WORKDIR /app

COPY package.json ./
RUN npm install

COPY . .

ENV NEXT_TELEMETRY_DISABLED 1

# Disable build-time lint checks to prevent build breakages if TypeScript is too strict during generation
# We can configure this in next.config.ts or build with ignores
RUN npm run build

EXPOSE 3000

CMD ["npm", "run", "start"]
