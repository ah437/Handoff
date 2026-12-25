title: Someone can't sign in
for: IT
matches: 

## What you see

After signing in, the person sees a message instead of the console.

| Message | Cause | Fix |
|---|---|---|
| Your account isn't in a Handoff group | They signed in, but have no role here | Add them to the right group in the identity provider |
| This sign-in link is out of date | They took too long or used the Back button | Start again |
| The sign-in token is not valid | Wrong issuer or client ID, or a server clock that is off | Check `OIDC_ISSUER`, `OIDC_CLIENT_ID` and the clock |

If the identity provider is down, IT can still use the local account.
