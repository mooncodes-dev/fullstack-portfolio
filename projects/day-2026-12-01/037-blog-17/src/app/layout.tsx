import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 가죽공예 입문 블로그",
  description: "가죽공예 입문 과정과 지갑 작품을 기록하고, 회원가입과 로그인으로 나만의 가죽공예 글을 관리할 수 있다. 작품 이름으로 글을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
