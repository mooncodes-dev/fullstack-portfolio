import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "UX 리서처 포트폴리오 사이트",
  description: "UX 리서처의 조사 보고서와 인사이트를 포트폴리오로 보여주고, 보고서 파일을 업로드할 수 있다. 방문자가 보고서에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
