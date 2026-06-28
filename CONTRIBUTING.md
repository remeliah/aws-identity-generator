# Contributing to AWS Identity Generator

Thank you for considering contributing to this project!

## Getting Started

1. Fork the repository
2. Clone your fork: `git clone https://github.com/your-username/aws-identity-generator.git`
3. Create a feature branch: `git checkout -b feature/your-feature`
4. Make your changes
5. Run tests and linters: `pre-commit run --all-files`
6. Commit your changes: `git commit -m "Add your feature"`
7. Push to your fork: `git push origin feature/your-feature`
8. Open a Pull Request

## Development Setup

```bash
# Install dependencies
pip install -r requirements.txt -r requirements-dev.txt
pre-commit install

# Run linters
ruff check .

# Format code
ruff format .

# Run tests
pytest

# Run all checks
pre-commit run --all-files
```

## Code Style

- Follow PEP 8 Python style guidelines
- Use type hints for all function signatures
- Write docstrings for public functions and classes
- Keep functions focused and single-purpose
- Use meaningful variable and function names

## Testing

- Write tests for new features
- Ensure existing tests pass before submitting PR
- Test edge cases and error conditions

## Pull Request Guidelines

- Keep PRs focused on a single feature or fix
- Write clear PR descriptions explaining the change
- Reference any related issues
- Ensure CI passes before requesting review
- Respond to review feedback promptly

## Code Review Process

- All PRs require review before merging
- Address reviewer feedback and questions
- Keep discussions constructive and professional
- Update your PR based on feedback

## Reporting Issues

- Use the issue template when reporting bugs
- Provide clear reproduction steps
- Include system information and logs
- Search existing issues before creating new ones

## Questions?

Feel free to open an issue for questions or discussion.
