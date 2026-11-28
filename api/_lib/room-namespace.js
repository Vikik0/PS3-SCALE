"use strict";

const DEFAULT_PREFIX = "cb-rooms/";
const PREVIEW_PREFIX = "cb-rooms-preview/";
const SAFE_PREFIX = /^cb-rooms(?:-[a-z0-9]+(?:-[a-z0-9]+)*)?\/$/;

function roomPrefixForEnvironment(env = process.env) {
  if (env.CB_ROOM_PREFIX !== undefined) {
    if (typeof env.CB_ROOM_PREFIX !== "string" || !SAFE_PREFIX.test(env.CB_ROOM_PREFIX)) {
      throw new Error("CB_ROOM_PREFIX must be a safe cb-rooms namespace ending with a slash.");
    }
    return env.CB_ROOM_PREFIX;
  }
  return env.VERCEL_ENV === "preview" ? PREVIEW_PREFIX : DEFAULT_PREFIX;
}

module.exports = { roomPrefixForEnvironment };
