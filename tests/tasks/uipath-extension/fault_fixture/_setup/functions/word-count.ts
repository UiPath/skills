import { defineFunction } from "@uipath/coded-functions-js-sdk";

export default defineFunction({
  name: "word-count",
  description: "Count the words in a text.",
  input: {
    type: "object",
    properties: { text: { type: "string", description: "Text to count." } },
    required: ["text"],
    additionalProperties: false,
  },
  output: {
    type: "object",
    properties: { words: { type: "integer", description: "Number of words." } },
    required: ["words"],
    additionalProperties: false,
  },
  async handler(input: { text: string }) {
    const text = input.text.trim();
    if (text === "") throw new Error("text is blank");
    return { words: text.split(/\s+/).length };
  },
});
