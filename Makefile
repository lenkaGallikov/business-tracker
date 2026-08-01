# Define variables
IMAGE_NAME = business-tracker-app
CONTAINER_NAME = tracker_instance
PORT = 8501

.PHONY: update run stop clean sync-mac

# Default action when you type 'make'
update: sync-mac stop clean build run

# Sync root app.py to the standalone macOS bundle folder
sync-mac:
	@echo "🔄 Syncing app.py to macOS executable tree..."
	@if [ -d "dist/RestaurantHub/_internal" ]; then \
		cp app.py dist/RestaurantHub/_internal/app.py; \
		echo "✅ macOS Desktop Bundle updated!"; \
	fi

build:
	@echo "🔨 Building the Docker image (no cache)..."
	docker build --no-cache -t $(IMAGE_NAME) .

run:
	@echo "🚀 Launching the container with live app.py mount..."
	docker run -d -p $(PORT):$(PORT) \
		-v "$$(pwd)/data:/app/data" \
		-v "$$(pwd)/app.py:/app/app.py" \
		--name $(CONTAINER_NAME) $(IMAGE_NAME)
	@echo "✅ App is live at http://localhost:$(PORT)"

stop:
	@echo "🛑 Stopping old container if it exists..."
	@docker stop $(CONTAINER_NAME) 2>/dev/null || true

clean:
	@echo "🧹 Removing old container profile..."
	@docker rm $(CONTAINER_NAME) 2>/dev/null || true