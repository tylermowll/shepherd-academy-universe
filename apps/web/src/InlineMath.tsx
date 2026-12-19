import katex from "katex";
import "katex/dist/katex.min.css";

export default function InlineMath({ source }: { source: string }) {
  return (
    <span
      dangerouslySetInnerHTML={{
        __html: katex.renderToString(source.slice(1, -1), {
          trust: false,
          throwOnError: false,
          maxExpand: 100,
          maxSize: 10,
          output: "htmlAndMathml",
          strict: "error",
        }),
      }}
    />
  );
}
