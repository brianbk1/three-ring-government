# Automatic Instagram posts

When a new post's slides (`public/blog/assets/<slug>-ig-1.png` and `-ig-2.png`) land on `main`, the
**Post to Instagram** workflow:

1. makes JPEG copies of both slides (Instagram's API takes JPEG only) and commits them, so the site deploys them;
2. waits until both are live at https://www.downthemiddle.ai/blog/assets/;
3. posts them as one carousel, with the first caption in `<slug>-caption.txt` (the part above `---` or `SHORT`, without its label line);
4. commits `<slug>-ig-posted.json` with the post's link, so the same slides are never posted twice.

Until the `IG_ACCESS_TOKEN` secret is set, the workflow does nothing. **Check Instagram token** runs
every Monday and fails (GitHub emails you) if the token stops working.

## One-time setup

It uses Meta's Instagram API with Unified Login (graph.facebook.com), which new Meta apps get.

1. **Instagram account:** a professional account (Business or Creator). No Facebook Page is needed.
2. **Meta app** (one app can serve several accounts): at developers.facebook.com, create an app with the
   **Manage messaging & content on Instagram** use case, owned by your business portfolio.
3. **Configuration:** **Use cases > Customize > API setup with Unified login > Create new configuration.**
   Keep the system-user token that never expires, choose the Instagram account(s), and make sure
   `instagram_basic` and `instagram_content_publish` are included. Save an HTTPS redirect URL, such as the site's home page.
4. **Token:** in **Generate access tokens** on the same page, click **Add account**, accept the tester invite in
   Instagram on the web (**Settings > Website permissions > Apps and websites > Tester invites**), then click
   **Generate token**. It is shown only once, so copy it straight into the next step.
5. **GitHub secret:** **Settings > Secrets and variables > Actions > New repository secret**, name `IG_ACCESS_TOKEN`.
   If the token can reach more than one Instagram account, also add a **variable** `IG_USERNAME` with this site's handle.
6. **Test:** **Actions > Check Instagram token > Run workflow** (it shows which account it will post as), then
   **Actions > Post to Instagram > Run workflow** with the slug of a post that is already on `main`.

Optional: the secret `IG_USER_ID` and the variable `IG_API_VERSION` (default `v26.0`).

## If something goes wrong

- A failed run shows a red X under **Actions**, and GitHub emails you. The log says which step and what Instagram answered.
- To post again after fixing it, run **Post to Instagram** by hand with the slug. Slides that already have a `-ig-posted.json` file are skipped.
