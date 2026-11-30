import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "볼더링 포럼",
  description: "볼더링 코스와 난이도를 토론하고, 방문자가 글에 좋아요를 누를 수 있다. 관리자가 게시글을 검수하고 회원을 관리할 수 있다. 회원가입과 로그인으로 회원을 구분한다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
