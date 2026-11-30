import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "명절 차례상 레시피 사이트",
  description: "명절 차례상에 올리는 음식을 소개하고, 회원가입과 로그인으로 나만의 차례상 레시피를 관리할 수 있다. 방문자가 레시피에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
