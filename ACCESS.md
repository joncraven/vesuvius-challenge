# Access

This repository is the share surface for Vesuvius Challenge submissions.

- Visibility: **private**
- Owner: `joncraven`
- Clone: `https://github.com/joncraven/vesuvius-challenge.git`

Invite a judge or collaborator (read-only):

```
gh repo collaborator add joncraven/vesuvius-challenge <github-username> --permission pull
```

Invite with write (maintainers only):

```
gh repo collaborator add joncraven/vesuvius-challenge <github-username> --permission push
```

List who can see it:

```
gh api repos/joncraven/vesuvius-challenge/collaborators --jq '.[].login'
```

This tree is a **fresh-history export**. It does not contain git history or
files from unrelated private projects.
