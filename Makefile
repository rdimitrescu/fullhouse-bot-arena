.PHONY: install demo test validate clean pack

install:
	pip3 install "eval7>=0.1.11" flask numpy scipy treys scikit-learn pytest textual rich

demo:
	python3 demo.py

test:
	python3 -m pytest tests/ -q

validate:
	@if [ -z "$(BOT)" ]; then echo "usage: make validate BOT=bots/mybot/bot.py"; exit 1; fi
	python3 sandbox/validator.py $(BOT)

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

# Zip for the course upload: every file git tracks or would track,
# so .git, .venv and __pycache__ are left out
pack:
	rm -f fullhouse-bot-arena.zip
	git ls-files -co --exclude-standard | while read -r f; do [ -f "$$f" ] && echo "$$f"; done | zip -q fullhouse-bot-arena.zip -@
	@du -h fullhouse-bot-arena.zip
