/**
 * Google Apps Script Scheduler for ai-WhatsApp-Channel
 *
 * Required Script Properties (Project Settings -> Script Properties):
 *   - GITHUB_OWNER : Your GitHub username or organization name
 *   - GITHUB_TOKEN : GitHub Personal Access Token (PAT) with `repo` / `actions:write` scope
 */

const REPO_NAME = "ai-WhatsApp-Channel";
const DISPATCH_EVENT_TYPE = "run-driver-news";

/**
 * Trigger the GitHub Actions workflow via repository_dispatch for a given region.
 *
 * @param {string} regionCode - Region code (e.g., "AU-SA", "JP-515-0000", "JP-460-0000")
 * @param {string=} channelId - Optional WhatsApp Channel ID override
 * @param {string=} topic - Channel topic ("driver_news", "tech_monetize", "dinner_recipe")
 */
function dispatchRegionNews(regionCode, channelId, topic) {
  const props = PropertiesService.getScriptProperties();
  const githubOwner = props.getProperty("GITHUB_OWNER");
  const githubToken = props.getProperty("GITHUB_TOKEN");

  if (!githubOwner || !githubToken) {
    throw new Error(
      "Missing Script Properties: GITHUB_OWNER and GITHUB_TOKEN must be configured."
    );
  }

  const url = `https://api.github.com/repos/${githubOwner}/${REPO_NAME}/dispatches`;
  const clientPayload = {
    region: regionCode || "AU-SA",
    topic: topic || "driver_news"
  };
  if (channelId) {
    clientPayload.channel_id = channelId;
  }

  const options = {
    method: "post",
    contentType: "application/json",
    headers: {
      Accept: "application/vnd.github+json",
      Authorization: `Bearer ${githubToken}`,
      "X-GitHub-Api-Version": "2022-11-28"
    },
    payload: JSON.stringify({
      event_type: DISPATCH_EVENT_TYPE,
      client_payload: clientPayload
    }),
    muteHttpExceptions: true
  };

  const response = UrlFetchApp.fetch(url, options);
  const statusCode = response.getResponseCode();
  if (statusCode < 200 || statusCode >= 300) {
    throw new Error(
      `GitHub dispatch failed (HTTP ${statusCode}): ${response.getContentText()}`
    );
  }

  Logger.log(
    `Successfully dispatched '${DISPATCH_EVENT_TYPE}' for region '${clientPayload.region}' (HTTP ${statusCode}).`
  );
}

// ============================================================================
// Ready-to-use Regional Wrapper Functions
// ============================================================================

function runAdelaide() {
  dispatchRegionNews("AU-SA");
}

function runSydney() {
  dispatchRegionNews("AU-NSW");
}

function runMelbourne() {
  dispatchRegionNews("AU-VIC");
}

function runTokyo() {
  dispatchRegionNews("JP-13");
}

function runJapan() {
  dispatchRegionNews("JP-100-0000");
}

function runMatsusaka() {
  dispatchRegionNews("JP-515-0000");
}

function runAichi() {
  dispatchRegionNews("JP-460-0000");
}

// ============================================================================
// Multi-Topic Channel Wrapper Functions (Set each Channel ID as needed)
// ============================================================================

function runTechMonetize() {
  const channelId = PropertiesService.getScriptProperties().getProperty("TECH_CHANNEL_ID") || "";
  dispatchRegionNews("JP-100-0000", channelId, "tech_monetize");
}

function runDinnerRecipe() {
  const channelId = PropertiesService.getScriptProperties().getProperty("RECIPE_CHANNEL_ID") || "";
  dispatchRegionNews("JP-515-0000", channelId, "dinner_recipe");
}

// ============================================================================
// Automated Daily Trigger Installer (06:00 & 12:00 Local Script Time)
// ============================================================================

/**
 * Removes existing triggers for the target handler and installs 06:00 & 12:00 daily triggers.
 * Change `targetHandler` to "runSydney", "runMelbourne", or "runTokyo" as needed.
 */
function installDailyTriggers() {
  const targetHandler = "runAdelaide";

  const existingTriggers = ScriptApp.getProjectTriggers();
  for (let i = 0; i < existingTriggers.length; i++) {
    if (existingTriggers[i].getHandlerFunction() === targetHandler) {
      ScriptApp.deleteTrigger(existingTriggers[i]);
    }
  }

  ScriptApp.newTrigger(targetHandler)
    .timeBased()
    .everyDays(1)
    .atHour(6)
    .nearMinute(0)
    .create();

  ScriptApp.newTrigger(targetHandler)
    .timeBased()
    .everyDays(1)
    .atHour(12)
    .nearMinute(0)
    .create();

  Logger.log(
    `Installed daily 06:00 and 12:00 triggers for '${targetHandler}'.`
  );
}
