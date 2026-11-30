import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "그릭요거트 활용 레시피 사이트",
  description: "그릭요거트로 만드는 요리와 디저트를 소개하고, 회원가입과 로그인으로 나만의 요거트 레시피를 관리할 수 있다. 방문자가 레시피에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
