"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { roomPrefixForEnvironment } = require("../api/_lib/room-namespace");

test("Vercel Preview deployments use an isolated room namespace", () => {
  assert.equal(roomPrefixForEnvironment({ VERCEL_ENV: "preview" }), "cb-rooms-preview/");
});

test("production and local development retain the existing room namespace", () => {
  assert.equal(roomPrefixForEnvironment({ VERCEL_ENV: "production" }), "cb-rooms/");
  assert.equal(roomPrefixForEnvironment({ VERCEL_ENV: "development" }), "cb-rooms/");
  assert.equal(roomPrefixForEnvironment({}), "cb-rooms/");
});

test("an explicit safe room namespace overrides the environment default", () => {
  assert.equal(
    roomPrefixForEnvironment({ VERCEL_ENV: "preview", CB_ROOM_PREFIX: "cb-rooms-staging/" }),
    "cb-rooms-staging/"
  );
});

test("unsafe custom room namespaces fail closed", () => {
  for (const prefix of ["../cb-rooms/", "/cb-rooms/", "cb-rooms", "cb-rooms/../production/"]) {
    assert.throws(
      () => roomPrefixForEnvironment({ CB_ROOM_PREFIX: prefix }),
      /safe cb-rooms namespace/
    );
  }
});
