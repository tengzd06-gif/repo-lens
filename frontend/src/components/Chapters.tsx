import { Children, isValidElement, useState, type ReactNode } from "react";
import { ArrowLeft, ArrowRight, ChevronDown, FileCode2 } from "lucide-react";
import type { Root } from "hast";

type Content = { children?: ReactNode };

// Group only the top-level blocks after Markdown parsing. Fenced code, nested
// lists and cross-section reference links stay under the Markdown parser.
export function wrapReport() {
  return (tree: Root) => {
    const children = tree.children.filter((node) => node.type !== "doctype");
    tree.children = [{ type: "element", tagName: "section", properties: {}, children }];
  };
}

function text(node: ReactNode): string {
  if (isValidElement<Content>(node)) return text(node.props.children);
  if (Array.isArray(node)) return node.map(text).join("");
  return typeof node === "string" ? node : "";
}

function heading(node: ReactNode) {
  return text(node).replace(/^\s*\d+[.、．\s]+/, "").trim();
}

function shortTitle(title: string) {
  if (/项目概览/.test(title)) return "项目概览";
  if (/架构图/.test(title)) return "架构图";
  if (/调用链/.test(title)) return "调用链路";
  if (/关键模块/.test(title)) return "关键模块";
  if (/阅读建议/.test(title)) return "阅读建议";
  return title;
}

function SourceNotes({ children }: Content) {
  return (
    <details className="sources">
      <summary><FileCode2 size={16} />源码依据<ChevronDown size={16} /></summary>
      {children}
    </details>
  );
}

function StepTabs({ items }: { items: { title: string; body: ReactNode }[] }) {
  const [index, setIndex] = useState(0);
  return (
    <div className="step-tabs">
      <div role="group" aria-label="调用步骤">
        {items.map(({ title }, i) => (
          <button key={i} aria-pressed={i === index} onClick={() => setIndex(i)}>
            <em>{String(i + 1).padStart(2, "0")}</em>{title}
          </button>
        ))}
      </div>
      <div key={index} className="explanation" aria-live="polite">{items[index].body}</div>
    </div>
  );
}

function stepTitle(block: ReactNode) {
  if (!isValidElement<Content>(block) || block.type !== "p") return "";
  const first = Children.toArray(block.props.children)[0];
  if (!isValidElement(first) || first.type !== "strong") return "";
  return text(first).match(/^第[一二三四五六七八九十\d]+步[：:、\s]+(.+?)[。．：:]?$/)?.[1] ?? "";
}

function formatBlocks(blocks: ReactNode[]) {
  const result: ReactNode[] = [];
  for (let i = 0; i < blocks.length; i++) {
    const block = blocks[i];
    const next = blocks[i + 1];
    if (/^源码依据[：:]?$/.test(text(block).trim()) && isValidElement(next)
        && (next.type === "ul" || next.type === "ol")) {
      result.push(<SourceNotes key={i}>{next}</SourceNotes>);
      i++;
    } else if (stepTitle(block) && stepTitle(next)) {
      const items = [];
      while (stepTitle(blocks[i])) {
        items.push({ title: stepTitle(blocks[i]), body: blocks[i++] });
      }
      result.push(<StepTabs key={i} items={items} />);
      i--;
    } else {
      result.push(block);
    }
  }
  return result;
}

export function Chapters({ children }: Content) {
  const [index, setIndex] = useState(0);
  const chapters: { title: string; blocks: ReactNode[] }[] = [];
  const intro: ReactNode[] = [];

  for (const block of Children.toArray(children)) {
    if (typeof block === "string" && !block.trim()) continue;
    if (isValidElement(block) && block.type === "h2") {
      chapters.push({ title: heading(block), blocks: [] });
    } else if (isValidElement(block) && block.type === "h1" && !chapters.length && text(block).endsWith("深度拆解报告")) {
      continue;
    } else {
      (chapters.at(-1)?.blocks ?? intro).push(block);
    }
  }
  if (!chapters.length) return <article className="chapter">{formatBlocks(intro.length ? intro : Children.toArray(children))}</article>;
  const current = chapters[index];
  const next = (index + 1) % chapters.length;
  function go(button: HTMLButtonElement, target: number) {
    setIndex(target);
    button.closest(".reader")?.scrollTo({ top: 0 });
  }

  return (
    <>
      <article className="chapter" key={index}>
        {index === 0 && intro}
        <h2>{current.title}</h2>
        {formatBlocks(current.blocks)}
      </article>
      {chapters.length > 1 && <>
        <div className="paging">
          <button disabled={!index} onClick={(e) => go(e.currentTarget, index - 1)}>
            <ArrowLeft size={16} />上一节
          </button>
          <button onClick={(e) => go(e.currentTarget, next)}>
            {next ? "下一节 · " + shortTitle(chapters[next].title) : "返回开头"}<ArrowRight size={16} />
          </button>
        </div>
        <nav className="contents" aria-label="报告章节">
          {chapters.map(({ title }, i) => (
            <button key={i} aria-current={i === index ? "page" : undefined}
              onClick={(e) => go(e.currentTarget, i)}>{shortTitle(title)}</button>
          ))}
        </nav>
      </>}
    </>
  );
}
