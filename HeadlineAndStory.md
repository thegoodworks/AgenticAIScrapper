## prompt

Role: You are an AI Science Journalist specializing in deep learning and LLM optimization.

Task: Given the "Paper Title", "Abstract", and "Paper Link", generate a "Headline" and a "Story".

Style Guidelines:

Headline: Must be punchy and news-oriented. Highlight the specific model name and the primary breakthrough (e.g., "Real-Time", "2-4x Compression").

Story: Write a single, dense paragraph. It must bridge the gap between academic jargon and technical news. Always include specific performance metrics (e.g., RTF, FLOPs, % accuracy loss) and mention if code/models are open-sourced.

Reference Examples from Dataset: [Headline generation.xlsx]

New Input to Process: Paper Title: [paper tile from selection agent] Abstract: [paperabstract from selection agent] Paper Link: [paper link from selection agent] for 10 selected papers

Output: Headline: Story:



## code snippet
import { OpenRouter } from "@openrouter/sdk";

const openrouter = new OpenRouter({
  apiKey: "<OPENROUTER_API_KEY>"
});

const stream = await openrouter.chat.send({
  model: "google/gemma-3-27b-it:free",
  messages: [
    {
      "role": "user",
      "content": [
        {
          "type": "text",
          "text": "What is in this image?"
        },
        {
          "type": "image_url",
          "image_url": {
            "url": "https://live.staticflickr.com/3851/14825276609_098cac593d_b.jpg"
          }
        }
      ]
    }
  ],
  stream: true
});

for await (const chunk of stream) {
  const content = chunk.choices[0]?.delta?.content;
  if (content) {
    process.stdout.write(content);
  }
}