# Saving Felicitadon updates

`version.json` holds the newest released version of Saving Felicitadon. Downloaded copies of the game read it to tell players when an update is out.

Play: https://sigmatic-productions.itch.io/saving-felicitadon-demo


kingdoms.json holds the newest version of Saving Felicitadon: Kingdoms; the itch.io copies of Kingdoms read it to show an update notice.

## Social posts
`social/` holds the Facebook and Instagram post queue. The **Social posts** workflow posts the next one on Mondays and Thursdays at 5:30 PM Eastern (release announcements in `social/release.json` go first), and starts the queue over when every post has gone out. It needs the repository secret `META_PAGE_TOKEN` (a Facebook Page access token for the Page linked to the Instagram account). Run it by hand from the Actions tab, with "Only show what would be posted" ticked to test.
