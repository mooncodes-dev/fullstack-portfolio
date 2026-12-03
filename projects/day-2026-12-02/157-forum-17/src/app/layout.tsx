import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "DIY 공방 포럼",
  description: "DIY 만들기 과정과 팁을 나누고, 작품 이름으로 글을 검색할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
