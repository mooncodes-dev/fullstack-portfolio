import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "베란다 정원 가꾸기 포럼",
  description: "베란다 정원 식물 관리법과 계절 팁을 공유하고, 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
