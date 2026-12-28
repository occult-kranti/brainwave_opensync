// Run manually in the reviewed owner editor. No queue, Drive or upload access needed.
function ocCheckOwnerChannel() {
  const expected = "UCm0mv4hgDkccJnxmzWqUQPw";
  ScriptApp.requireScopes(ScriptApp.AuthMode.FULL, ["https://www.googleapis.com/auth/youtube.readonly"]);
  const response = YouTube.Channels.list("id", {mine:true, maxResults:50});
  if (response.nextPageToken || !Array.isArray(response.items) ||
      response.items.length !== 1 || response.items[0].id !== expected) {
    throw Error("Wrong or ambiguous YouTube channel. Stop.");
  }
  console.log("READ_ONLY_CHANNEL_MATCH " + expected);
  return expected;
}
