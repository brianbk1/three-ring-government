# Automatic Instagram posts

When a new post's slides (`public/blog/assets/<slug>-ig-1.png` and `-ig-2.png`) land on `main`, the
**Post to Instagram** workflow:

1. makes JPEG copies of both slides (Instagram's API takes JPEG only) and commits them, so the site deploys them;
2. waits until both are live at https://www.downthemiddle.ai/blog/assets/;
3. posts them as one carousel, with the first caption in `<slug>-caption.txt` (the part above `---` or `SHORT`, without its label line);
4. commits `<slug>-ig-posted.json` with the post's link, so the same slides are never posted twice.

Until the `IG_ACCESS_TOKEN` secret is set, the workflow does nothing.

## One-time setup

1. **Instagram account:** it must be a professional account (Business or Creator). No Facebook Page is needed.
2. **Meta app:** at developers.facebook.com, create an app with the Instagram use case (one app can serve several of your Instagram accounts).
   Open **Instagram > API setup with Instagram business login**, add your Instagram account, and click **Generate token** next to it.
   Allow publishing (`instagram_business_basic` and `instagram_business_content_publish`). Copy the token. It lasts 60 days.
   Your own accounts only need Standard Access, so no App Review.
3. **GitHub secret:** in this repo, **Settings > Secrets and variables > Actions > New repository secret**,
   name `IG_ACCESS_TOKEN`, value the token.
4. **Token renewal:** create a fine-grained personal access token at github.com/settings/personal-access-tokens,
   with access to this repository only and the **Secrets: Read and write** permission. Save it as the secret `SECRETS_PAT`.
   The **Refresh Instagram token** workflow then renews the Instagram token every Monday. Without it, the token expires after 60 days.
5. **Test:** **Actions > Post to Instagram > Run workflow**, and enter the slug of a post that is already on `main`.

Optional: the secret `IG_USER_ID` (otherwise looked up from the token) and the variable `IG_API_VERSION` (default `v26.0`).

## If something goes wrong

- A failed run shows a red X under **Actions**, and GitHub emails you. The log says which step and what Instagram answered.
- To post again after fixing it, run **Post to Instagram** by hand with the slug. Slides that already have a `-ig-posted.json` file are skipped.
