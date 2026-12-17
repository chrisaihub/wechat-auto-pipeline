.PHONY: build up down logs once dry probe plan shell clean

build:
	docker compose build

up:
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f --tail=200

once:
	docker compose exec wechat-auto python -m app.main --once

dry:
	docker compose exec wechat-auto python -m app.main --dry-run

probe:
	docker compose exec wechat-auto python -m app.main --probe

plan:
	docker compose exec wechat-auto python -m app.main --plan

shell:
	docker compose exec wechat-auto bash
