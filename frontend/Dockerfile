# ============ Build stage ============
FROM node:20-alpine AS builder

WORKDIR /app

COPY package.json package-lock.json* ./
RUN npm install --no-audit --no-fund

COPY . .

ARG VITE_API_BASE=/api/v1
ENV VITE_API_BASE=${VITE_API_BASE}

# AMap (高德) JS API key — injected at build time into index.html.
ARG VITE_AMAP_JS_KEY
ENV VITE_AMAP_JS_KEY=${VITE_AMAP_JS_KEY}

# Replace the __VITE_AMAP_JS_KEY__ placeholder in index.html before Vite
# bundles it, so the <script src="...&key=..."> tag ends up with the real
# key at runtime.
RUN if [ -n "$VITE_AMAP_JS_KEY" ]; then \
      sed -i "s|__VITE_AMAP_JS_KEY__|${VITE_AMAP_JS_KEY}|g" /app/index.html; \
    else \
      echo "warning: VITE_AMAP_JS_KEY not set, leaving placeholder"; \
    fi

RUN npm run build

# ============ Runtime stage ============
FROM nginx:1.25-alpine AS runtime

# Copy built assets
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy nginx config
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD wget -q --spider http://127.0.0.1/ || exit 1

CMD ["nginx", "-g", "daemon off;"]