import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "주택 건축가 포트폴리오",
  description: "건축 설계 작업물과 도면을 소개하고, 프로젝트 이름으로 검색할 수 있다. 방문자가 프로젝트에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
