import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "기타 연주 포럼",
  description: "기타 연주 질문과 코드 팁을 나누고, 곡 이름으로 게시글을 검색할 수 있다. 방문자가 게시글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
