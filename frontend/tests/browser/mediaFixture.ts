import { test as base } from "@playwright/test";
// Chrome's synthetic camera can disappear between contexts in one process on
// Windows. Keep camera scenarios in their own processes, without retries.
export const mediaTest = base.extend({
  context: async (
    { playwright, browserName, launchOptions, channel, baseURL },
    use,
  ) => {
    const browser = await playwright[browserName].launch({
      ...launchOptions,
      channel,
    });
    const context = await browser.newContext({ baseURL });
    try {
      await use(context);
    } finally {
      await browser.close();
    }
  },
});
