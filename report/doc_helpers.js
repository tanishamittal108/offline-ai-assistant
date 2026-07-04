// report/doc_helpers.js
// ========================
// Small reusable docx-js building blocks shared by build_report.js, so
// the final document has consistent typography, table styling, and
// callout formatting throughout its ~9 sections.

const {
  Paragraph, TextRun, Table, TableRow, TableCell, Header, Footer,
  AlignmentType, LevelFormat, HeadingLevel, BorderStyle, WidthType,
  ShadingType, VerticalAlign, PageNumber, PageBreak, ImageRun,
  TableOfContents,
} = require("docx");

const PAGE_WIDTH_DXA = 12240;
const PAGE_HEIGHT_DXA = 15840;
const MARGIN_DXA = 1440;
const CONTENT_WIDTH_DXA = PAGE_WIDTH_DXA - MARGIN_DXA * 2; // 9360

const ACCENT = "2E5C8A";       // primary heading / accent color
const ACCENT_LIGHT = "DCE8F2"; // table header shading
const MUTED = "6B7280";        // captions / footnote-style text
const BORDER_COLOR = "CCCCCC";

const cellBorder = { style: BorderStyle.SINGLE, size: 1, color: BORDER_COLOR };
const allBorders = { top: cellBorder, bottom: cellBorder, left: cellBorder, right: cellBorder };

function heading1(text) {
  return new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(text)] });
}

function heading2(text) {
  return new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(text)] });
}

function heading3(text) {
  return new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(text)] });
}

function body(text, opts = {}) {
  return new Paragraph({
    spacing: { after: 160 },
    children: [new TextRun({ text, ...opts })],
  });
}

function bullet(text, refKey = "bullets") {
  return new Paragraph({
    numbering: { reference: refKey, level: 0 },
    spacing: { after: 80 },
    children: [new TextRun(text)],
  });
}

function caption(text) {
  return new Paragraph({
    spacing: { before: 80, after: 240 },
    children: [new TextRun({ text, italics: true, size: 20, color: MUTED })],
  });
}

/** A visually distinct callout box (used for "Why this matters" explanations) */
function calloutBox(title, text) {
  return new Table({
    width: { size: CONTENT_WIDTH_DXA, type: WidthType.DXA },
    columnWidths: [CONTENT_WIDTH_DXA],
    rows: [
      new TableRow({
        children: [
          new TableCell({
            borders: allBorders,
            width: { size: CONTENT_WIDTH_DXA, type: WidthType.DXA },
            shading: { fill: ACCENT_LIGHT, type: ShadingType.CLEAR },
            margins: { top: 160, bottom: 160, left: 200, right: 200 },
            children: [
              new Paragraph({
                spacing: { after: 80 },
                children: [new TextRun({ text: title, bold: true, color: ACCENT })],
              }),
              new Paragraph({ children: [new TextRun({ text })] }),
            ],
          }),
        ],
      }),
    ],
  });
}

/**
 * Builds a simple data table from headers + row arrays.
 * widths: array of DXA widths that must sum to CONTENT_WIDTH_DXA.
 */
function dataTable(headers, rows, widths) {
  const colWidths = widths || headers.map(() => Math.floor(CONTENT_WIDTH_DXA / headers.length));

  const headerRow = new TableRow({
    children: headers.map(
      (h, i) =>
        new TableCell({
          borders: allBorders,
          width: { size: colWidths[i], type: WidthType.DXA },
          shading: { fill: ACCENT, type: ShadingType.CLEAR },
          verticalAlign: VerticalAlign.CENTER,
          margins: { top: 80, bottom: 80, left: 120, right: 120 },
          children: [
            new Paragraph({
              children: [new TextRun({ text: h, bold: true, color: "FFFFFF", size: 20 })],
            }),
          ],
        })
    ),
  });

  const bodyRows = rows.map(
    (row, rowIdx) =>
      new TableRow({
        children: row.map(
          (cellText, i) =>
            new TableCell({
              borders: allBorders,
              width: { size: colWidths[i], type: WidthType.DXA },
              verticalAlign: VerticalAlign.CENTER,
              shading: {
                fill: rowIdx % 2 === 0 ? "FFFFFF" : "F7F9FB",
                type: ShadingType.CLEAR,
              },
              margins: { top: 70, bottom: 70, left: 120, right: 120 },
              children: [
                new Paragraph({
                  children: [new TextRun({ text: String(cellText), size: 20 })],
                }),
              ],
            })
        ),
      })
  );

  return new Table({
    width: { size: CONTENT_WIDTH_DXA, type: WidthType.DXA },
    columnWidths: colWidths,
    rows: [headerRow, ...bodyRows],
  });
}

function pendingNotice(whatIsPending) {
  return new Table({
    width: { size: CONTENT_WIDTH_DXA, type: WidthType.DXA },
    columnWidths: [CONTENT_WIDTH_DXA],
    rows: [
      new TableRow({
        children: [
          new TableCell({
            borders: allBorders,
            width: { size: CONTENT_WIDTH_DXA, type: WidthType.DXA },
            shading: { fill: "FFF4E5", type: ShadingType.CLEAR },
            margins: { top: 160, bottom: 160, left: 200, right: 200 },
            children: [
              new Paragraph({
                spacing: { after: 80 },
                children: [new TextRun({ text: "Data Pending", bold: true, color: "B45309" })],
              }),
              new Paragraph({
                children: [
                  new TextRun({
                    text: `${whatIsPending} This section will auto-populate with real, measured results the next time this report is generated after running the corresponding benchmark script on your machine. No placeholder numbers are shown here intentionally -- fabricated benchmark data would undermine the credibility of this report.`,
                  }),
                ],
              }),
            ],
          }),
        ],
      }),
    ],
  });
}

function chartImage(imagePath, widthPx = 600, heightPx = 360) {
  const fs = require("fs");
  if (!imagePath || !fs.existsSync(imagePath)) return null;
  return new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 120, after: 80 },
    children: [
      new ImageRun({
        type: "png",
        data: fs.readFileSync(imagePath),
        transformation: { width: widthPx, height: heightPx },
        altText: { title: "Benchmark chart", description: "Benchmark comparison chart", name: "chart" },
      }),
    ],
  });
}

function pageBreak() {
  return new Paragraph({ children: [new PageBreak()] });
}

function tocPage() {
  return [
    heading1("Table of Contents"),
    new Paragraph({
      spacing: { after: 200 },
      children: [
        new TextRun({
          text: "(In Word: right-click this area and choose \"Update Field\", or press Ctrl+A then F9, to populate the table of contents.)",
          italics: true,
          size: 18,
          color: MUTED,
        }),
      ],
    }),
    new TableOfContents("Table of Contents", { hyperlink: true, headingStyleRange: "1-2" }),
    pageBreak(),
  ];
}

const numberingConfig = {
  config: [
    {
      reference: "bullets",
      levels: [
        {
          level: 0,
          format: LevelFormat.BULLET,
          text: "•",
          alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 720, hanging: 360 } } },
        },
      ],
    },
    {
      reference: "numbers",
      levels: [
        {
          level: 0,
          format: LevelFormat.DECIMAL,
          text: "%1.",
          alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 720, hanging: 360 } } },
        },
      ],
    },
  ],
};

function buildHeaderFooter(projectTitle) {
  return {
    header: new Header({
      children: [
        new Paragraph({
          children: [new TextRun({ text: projectTitle, size: 16, color: MUTED })],
        }),
      ],
    }),
    footer: new Footer({
      children: [
        new Paragraph({
          alignment: AlignmentType.CENTER,
          children: [
            new TextRun({ text: "Page ", size: 16, color: MUTED }),
            new TextRun({ children: [PageNumber.CURRENT], size: 16, color: MUTED }),
            new TextRun({ text: " of ", size: 16, color: MUTED }),
            new TextRun({ children: [PageNumber.TOTAL_PAGES], size: 16, color: MUTED }),
          ],
        }),
      ],
    }),
  };
}

module.exports = {
  PAGE_WIDTH_DXA, PAGE_HEIGHT_DXA, MARGIN_DXA, CONTENT_WIDTH_DXA,
  ACCENT, ACCENT_LIGHT, MUTED, allBorders,
  heading1, heading2, heading3, body, bullet, caption,
  calloutBox, dataTable, pendingNotice, chartImage, pageBreak, tocPage,
  numberingConfig, buildHeaderFooter,
};
