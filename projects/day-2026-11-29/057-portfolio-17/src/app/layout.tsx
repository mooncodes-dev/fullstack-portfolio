import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "여행 에세이 작가 포트폴리오",
  description: "쓴 여행 에세이와 사진 글을 소개하고, 여행지 이름으로 검색할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
