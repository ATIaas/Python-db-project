# How the project tree is structured:

## Overall Structure:
1. Main branch
2. Development branch
3. Feature branches

- Our intention is to have a "stable" branch which users can rely on, while having an "experimental" branch with more up to date features but less time in the oven, so to speak.

## Merging rules:
- Each pull request needs aproval from at least two other members.
- Tests do not all have to give green if well justified. They do, however, when merging to main.
- Each feature should be tied to at least one issue.

## Main: 
- The "stable" branch. Is only updated when writing docs or merging with development.

## Development:
- "Experimental" branch. All features branch and merge from and into here. Will only merge into main if all tests are green.
- Version names will be X.X.X.experimental.

## Features:
- Each branch is dedicated to only one feature at a time.
- Feature branch should be closed after the pull request is accepted.
- Requires aproval of at least two members to merge with experimental.
- Naming convention: (feat / fix / chore): description. Example: "fix: 1 + 1 is no longer 2.1"
