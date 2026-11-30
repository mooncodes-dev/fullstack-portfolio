import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "외국어 학습 포럼",
  description: "외국어 학습법과 표현을 공유하고, 표현으로 글을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
