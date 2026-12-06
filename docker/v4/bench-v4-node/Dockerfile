# bench-v4-node: Node 24 com type stripping nativo de TypeScript; sem dependências npm
FROM node:24-bookworm-slim
ENV NODE_ENV=test \
    NO_UPDATE_NOTIFIER=1 \
    NPM_CONFIG_UPDATE_NOTIFIER=false
RUN mkdir -p /work && chown node:node /work
USER node
WORKDIR /work
CMD ["node", "--test", "testes_ocultos/**/*.test.ts"]
