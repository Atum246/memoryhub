# 🤝 Contributing to MemoryHub

Thank you for your interest in contributing to MemoryHub! Every contribution helps AI agents remember better. 🧠⚡

## 🚀 Quick Start

```bash
# Fork & clone
git clone https://github.com/YOUR_USERNAME/memoryhub.git
cd memoryhub

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install in dev mode
pip install -e ".[dev]"

# Run tests
pytest tests/ -v

# Start dev server
memoryhub serve --reload
```

## 📋 Development Workflow

1. **Fork** the repository
2. **Create a branch**: `git checkout -b feature/amazing-feature`
3. **Make changes** and add tests
4. **Run tests**: `pytest tests/ -v`
5. **Run linter**: `ruff check memoryhub/`
6. **Commit**: `git commit -m 'feat: add amazing feature'`
7. **Push**: `git push origin feature/amazing-feature`
8. **Open a Pull Request**

## 🧪 Testing

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=memoryhub --cov-report=html

# Run specific test
pytest tests/test_api.py::TestMemories -v
```

## 📝 Code Style

- We use **Ruff** for linting and formatting
- Max line length: **100 characters**
- Type hints are encouraged
- Docstrings for all public methods

```bash
# Format code
ruff format memoryhub/

# Check linting
ruff check memoryhub/

# Fix auto-fixable issues
ruff check --fix memoryhub/
```

## 🐛 Bug Reports

When filing a bug, please include:
- MemoryHub version (`memoryhub --version`)
- Python version
- OS and environment details
- Steps to reproduce
- Expected vs actual behavior
- Relevant logs

## 💡 Feature Requests

We love feature ideas! Please:
- Check existing issues first
- Describe the use case clearly
- Explain why it's useful for AI agents

## 🏗️ Project Structure

```
memoryhub/
├── memoryhub/
│   ├── api/           # FastAPI routes
│   ├── core/          # Business logic (auth, embeddings, context, etc.)
│   ├── models/        # Pydantic data models
│   ├── storage/       # Database layer (SQLAlchemy)
│   ├── utils/         # Utilities (sensitive detection, etc.)
│   ├── cli/           # CLI tool
│   ├── config.py      # Configuration management
│   └── app.py         # FastAPI application entry
├── tests/             # Test suite
├── examples/          # Integration examples
├── docs/              # Documentation
└── assets/            # Logos, images
```

## 🎯 Areas We Need Help With

- 🔌 **Integrations**: LangChain, LlamaIndex, CrewAI, AutoGen adapters
- 📦 **SDKs**: JavaScript/TypeScript SDK for Node.js agents
- 🎨 **Dashboard**: Web UI for browsing and managing memories
- 📊 **Analytics**: Memory usage visualization and insights
- 🔒 **Security**: Audit and hardening
- 📖 **Docs**: Tutorials, guides, video walkthroughs
- 🧪 **Testing**: More edge cases, load testing, integration tests
- 🌐 **i18n**: Internationalization support

## 📜 Code of Conduct

Be kind, be respectful, be constructive. We're all here to make AI agents better.

## 📄 License

By contributing, you agree that your contributions will be licensed under the MIT License.

---

**Thank you for helping solve AI amnesia!** 🧠💜
