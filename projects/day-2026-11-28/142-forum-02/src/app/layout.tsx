import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "책 토론 포럼",
  description: "읽은 책의 주제와 감상을 토론하고, 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
