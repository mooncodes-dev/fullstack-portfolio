import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "베이킹 질문 포럼",
  description: "베이킹 중 생긴 궁금증을 묻고 답하고, 질문 제목으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
