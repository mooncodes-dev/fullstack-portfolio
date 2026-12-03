import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "약사의 자기소개 페이지",
  description: "약사 경력과 건강 상식, 복약 지도를 소개하고, 주제별로 글을 검색할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
