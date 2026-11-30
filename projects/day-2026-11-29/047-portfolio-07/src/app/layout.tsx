import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "피부 관리사 포트폴리오",
  description: "관리한 피부 사례와 관리법을 소개하고, 회원가입과 로그인으로 나만의 관리 사례를 관리할 수 있다. 방문자가 사례에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
