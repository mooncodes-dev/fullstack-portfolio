import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "낚시 포럼",
  description: "낚시터 정보와 조과를 공유하고, 회원가입과 로그인으로 나만의 글을 관리할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
