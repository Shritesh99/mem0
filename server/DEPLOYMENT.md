# Docker Deployment Guide

This guide covers deploying the Mem0 API server to Docker Hub and running it in production.

## Prerequisites

- Docker installed
- Docker Hub account
- PostgreSQL database (or use the included pgvector container)

## Building and Pushing to Docker Hub

### 1. Configure the image name

Edit `.env` to set your Docker Hub image name:

```bash
DOCKER_IMAGE=your-dockerhub-username/mem0-api-server
DOCKER_TAG=latest
```

### 2. Build the Docker image

```bash
make docker-build
```

Or manually:

```bash
docker build -t your-dockerhub-username/mem0-api-server:latest .
```

### 3. Push to Docker Hub

```bash
make docker-push
```

Or manually:

```bash
docker push your-dockerhub-username/mem0-api-server:latest
```

## Production Deployment

### 1. Configure environment variables

Copy the example environment file and configure it:

```bash
cp .env.example .env
```

Edit `.env` with your settings:

```bash
# Docker Hub image
DOCKER_IMAGE=your-dockerhub-username/mem0-api-server:latest

# API port
API_PORT=8888

# PostgreSQL configuration
POSTGRES_PASSWORD=your_secure_password_here

# Authentication
JWT_SECRET=generate_with_openssl_rand_base64_48
AUTH_DISABLED=false

# LLM/Embedder provider
OPENAI_API_KEY=your_openai_api_key_here
```

### 2. Configure Mem0 settings

Copy the example config and customize it:

```bash
cp config/config.json.example config/config.json
```

Edit `config/config.json` to configure LLM, embedder, and vector store settings:

```json
{
  "vector_store": {
    "provider": "pgvector",
    "config": {
      "embedding_model_dims": 768
    }
  },
  "llm": {
    "provider": "openai",
    "config": {
      "model": "gpt-4.1-nano-2025-04-14"
    }
  },
  "embedder": {
    "provider": "openai",
    "config": {
      "model": "text-embedding-3-small"
    }
  }
}
```

**Important:** Set `embedding_model_dims` to match your embedding model's output dimensions:
- OpenAI `text-embedding-3-small`: 1536
- OpenAI `text-embedding-3-large`: 3072
- Nomic embeddings: 768
- Other models: Check the model documentation

### 3. Start the production stack

```bash
make prod-up
```

Or manually:

```bash
docker compose -f docker-compose.prod.yml up -d
```

### 4. View logs

```bash
make prod-logs
```

Or manually:

```bash
docker compose -f docker-compose.prod.yml logs -f
```

### 5. Stop the stack

```bash
make prod-down
```

Or manually:

```bash
docker compose -f docker-compose.prod.yml down
```

## Configuration Options

### Environment Variables (.env)

The `.env` file controls:

- **DOCKER_IMAGE**: Docker Hub image name and tag
- **API_PORT**: Port to expose the API on
- **POSTGRES_***: PostgreSQL connection settings
- **JWT_SECRET**: Secret for JWT token signing
- **AUTH_DISABLED**: Set to `true` for local development only
- **OPENAI_API_KEY**: API key for OpenAI (or other provider)
- **MEM0_DEFAULT_LLM_MODEL**: Default LLM model
- **MEM0_DEFAULT_EMBEDDER_MODEL**: Default embedding model
- **MEM0_TELEMETRY**: Enable/disable anonymous telemetry

### Mem0 Config (config/config.json)

The `config.json` file controls:

- **vector_store**: Vector database configuration (pgvector settings)
- **llm**: LLM provider and model configuration
- **embedder**: Embedding provider and model configuration
- **custom_instructions**: Custom memory extraction instructions

Values in `config.json` override environment variable defaults.

### Volume Mounts

The production setup mounts:

- `./history:/app/history` - Persistent history database
- `./config:/app/config:ro` - Read-only config directory

## Security Notes

1. **Never commit `.env` or `config/config.json` to version control**
2. Use strong passwords for `POSTGRES_PASSWORD` and `JWT_SECRET`
3. Generate JWT_SECRET with: `openssl rand -base64 48`
4. Keep `AUTH_DISABLED=false` in production
5. Use environment variable references in config.json for secrets: `"api_key": "env:OPENAI_API_KEY"`

## Troubleshooting

### Dimension mismatch error

If you see `expected X dimensions, not Y`, update `embedding_model_dims` in `config.json` to match your embedding model, then reset the database:

```bash
curl -X POST http://localhost:8888/reset
```

### Port already in use

Change `API_PORT` in `.env` to an available port.

### Database connection errors

Ensure PostgreSQL is running and credentials in `.env` match the database configuration.

## Development vs Production

- **Development**: Use `docker-compose.yaml` with hot reload and dashboard
- **Production**: Use `docker-compose.prod.yml` with optimized settings

Development commands:
- `make up` - Start development stack with dashboard
- `make down` - Stop development stack

Production commands:
- `make prod-up` - Start production stack
- `make prod-down` - Stop production stack
