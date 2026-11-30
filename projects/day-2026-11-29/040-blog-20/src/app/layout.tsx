import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "세대를 잇는 일상 블로그 플랫폼",
  description: "여러 세대의 일상을 함께 기록하고, 세대별로 글을 검색할 수 있다. 관리자가 글을 승인하고 회원을 관리할 수 있다. 회원가입과 로그인으로 회원을 구분한다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
