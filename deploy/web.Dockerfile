# Adrian web app image (Next.js).
#
# Big picture: build once with the public address baked in (NEXT_PUBLIC_API_URL is read
# at build time), then run only the small standalone server Next.js produces.
#
# SITE_URL is the site's own public address for search engines (canonical links, the
# WebSite description; round-2 plan §7). Leave it empty until Adrian has its real
# domain: then every page asks not to be listed. Setting it needs a rebuild.

FROM node:24-slim AS build
RUN corepack enable
WORKDIR /app
COPY apps/web/package.json apps/web/pnpm-lock.yaml apps/web/pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY apps/web/ ./
ARG NEXT_PUBLIC_API_URL
ARG SITE_URL=""
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL \
    SITE_URL=$SITE_URL \
    NEXT_OUTPUT=standalone \
    NEXT_TELEMETRY_DISABLED=1
RUN pnpm build

FROM node:24-slim
WORKDIR /app
# Again at run time: / and /checks are rebuilt hourly by the server, and must keep the
# same SITE_URL the build used.
ARG SITE_URL=""
ENV NODE_ENV=production PORT=3000 HOSTNAME=0.0.0.0 NEXT_TELEMETRY_DISABLED=1 SITE_URL=$SITE_URL
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
# Files served as they are (the line-art scripts in /hairline, app icons). The standalone
# server doesn't include them, so without this line they answer 404 in production.
COPY --from=build /app/public ./public
USER node
EXPOSE 3000
CMD ["node", "server.js"]
